# attendance-system/app.py
import socket
from flask import Flask, render_template, request, jsonify, session, send_file, Response, redirect, url_for
import qrcode
from io import BytesIO, StringIO
import csv
from datetime import datetime
import json # Added for proper JSON handling

from database import init_db, get_active_session, start_session, end_session, add_attendance, get_attendance_for_session, add_student, get_student_by_student_id, get_student_by_credential_id, update_sign_count
from webauthn_server import generate_reg_options, verify_reg_response, generate_auth_options, verify_auth_response, options_to_json, bytes_to_base64url, base64url_to_bytes

app = Flask(__name__)
app.secret_key = 'super_secret_key' 

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.254.254.254', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

# FIX: Auto-detect IP, but allow for easy manual override for mobile hotspots. 
# If 192.168.20.84 is failing, uncomment the next line and put your exact hotspot IP.
LOCAL_IP = get_local_ip() 
# LOCAL_IP = '192.168.43.1' # <-- We will Hardcode  hot the spot IP here if auto-detect grabs the wrong adapter

PORT = 5000
RP_ID = LOCAL_IP
RP_NAME = "Local Attendance System"
EXPECTED_ORIGIN = f"https://attendance.local:5000" # Note: Must exactly match the URL students scan

init_db()

@app.route('/')
def index():
    return redirect(url_for('student'))

@app.route('/lecturer')
def lecturer_dashboard():
    return render_template('lecturer_dashboard.html', LOCAL_IP=LOCAL_IP) # FIX: Passed LOCAL_IP to template

@app.route('/qr')
def qr_code():
    url = f"https://attendance.local:5000/student"
    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return Response(buf, mimetype='image/png')

@app.route('/student')
def student():
    active_session = get_active_session()
    if not active_session:
        return "No active session. Please wait for the lecturer to start a session."
    return render_template('student_mark.html') 

@app.route('/enroll')
def enroll():
    active_session = get_active_session()
    if not active_session:
        return "No active session."
    return render_template('student_enroll.html')

@app.route('/mark')
def mark():
    active_session = get_active_session()
    if not active_session:
        return "No active session."
    return render_template('student_mark.html')

@app.route('/api/session/start', methods=['POST'])
def api_start_session():
    course = request.json.get('course')
    if not course:
        return jsonify({'error': 'Course required'}), 400
    start_session(course)
    return jsonify({'success': True})

@app.route('/api/session/end', methods=['POST'])
def api_end_session():
    end_session()
    return jsonify({'success': True})

@app.route('/api/attendance/list')
def api_attendance_list():
    active_session = get_active_session()
    if not active_session:
        return jsonify([])
    attendees = get_attendance_for_session(active_session['id'])
    return jsonify([{'name': att['name'], 'student_id': att['student_id'], 'timestamp': att['timestamp']} for att in attendees])

@app.route('/api/attendance/export')
def api_attendance_export():
    active_session = get_active_session()
    if not active_session:
        return "No active session", 400
    attendees = get_attendance_for_session(active_session['id'])
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Name', 'Student ID', 'Timestamp'])
    for att in attendees:
        writer.writerow([att['name'], att['student_id'], att['timestamp']])
    return Response(output.getvalue(), mimetype='text/csv', headers={'Content-disposition': 'attachment; filename=attendance.csv'})

@app.route('/api/register/begin', methods=['POST'])
def register_begin():
    active_session = get_active_session()
    if not active_session:
        return jsonify({'error': 'No active session'}), 403

    student_id = request.form.get('student_id')
    name = request.form.get('name')
    if not student_id or not name:
        return jsonify({'error': 'Student ID and name required'}), 400

    if get_student_by_student_id(student_id):
        return jsonify({'error': 'Student ID already enrolled'}), 400

    user_id = student_id.encode('utf-8')
    if len(user_id) > 255:
        return jsonify({'error': 'Student ID too long'}), 400

    options = generate_reg_options(RP_ID, RP_NAME, user_id, name, name)
    session['challenge'] = bytes_to_base64url(options.challenge)
    session['temp_student_id'] = student_id
    session['temp_name'] = name
    
    #Key FIX I will never forget: options_to_json returns a string. We must return it with the correct application/json mimetype.
    return Response(options_to_json(options), mimetype='application/json')

@app.route('/api/register/complete', methods=['POST'])
def register_complete():
    credential_json = request.get_data(as_text=True)
    challenge = session.pop('challenge', None)
    if not challenge:
        return jsonify({'error': 'No challenge found'}), 400

    try:
        verification = verify_reg_response(credential_json, challenge, RP_ID, EXPECTED_ORIGIN)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

    student_id = session.pop('temp_student_id')
    name = session.pop('temp_name')
    
    user_handle = bytes_to_base64url(student_id.encode('utf-8'))
    credential_id = bytes_to_base64url(verification.credential_id)
    public_key = bytes_to_base64url(verification.credential_public_key)
    sign_count = verification.sign_count

    add_student(student_id, name, user_handle, credential_id, public_key, sign_count)
    return jsonify({'success': True})

@app.route('/api/auth/begin', methods=['GET'])
def auth_begin():
    active_session = get_active_session()
    if not active_session:
        return jsonify({'error': 'No active session'}), 403

    options = generate_auth_options(RP_ID)
    session['challenge'] = bytes_to_base64url(options.challenge)
    
    # FIX/CHECK: i have to Ensure application/json mimetype
    return Response(options_to_json(options), mimetype='application/json')

@app.route('/api/auth/complete', methods=['POST'])
def auth_complete():
    challenge = session.pop('challenge', None)
    if not challenge:
        return jsonify({'error': 'No challenge found'}), 400

    credential_json = request.get_data(as_text=True)
    cred_dict = json.loads(credential_json)
    credential_id = cred_dict['id'] 

    student = get_student_by_credential_id(credential_id)
    if not student:
        return jsonify({'error': 'Credential not found'}), 400

    public_key = student['public_key']
    sign_count = student['sign_count']

    try:
        verification = verify_auth_response(credential_json, challenge, RP_ID, EXPECTED_ORIGIN, public_key, sign_count)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

    update_sign_count(credential_id, verification.new_sign_count)

    active_session = get_active_session()
    if not active_session:
        return jsonify({'error': 'No active session'}), 403

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    add_attendance(student['student_id'], active_session['id'], now)

    return jsonify({'success': True})

if __name__ == '__main__':
    print(f"Server running at https://attendance.local:5000")
    # NOTE: You MUST access via HTTPS. If you type HTTP by mistake, it will say "took too long to respond".
    app.run(host='0.0.0.0', port=PORT, ssl_context=('cert.pem','key.pem'))