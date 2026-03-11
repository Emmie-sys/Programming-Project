# attendance-system/webauthn_server.py

from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
    options_to_json,
)
from webauthn.helpers import (
    bytes_to_base64url,
    base64url_to_bytes,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    UserVerificationRequirement,
    ResidentKeyRequirement,
)


def generate_reg_options(rp_id, rp_name, user_id, user_name, user_display_name):
    return generate_registration_options(
        rp_id=rp_id,
        rp_name=rp_name,
        user_id=user_id,
        user_name=user_name,
        user_display_name=user_display_name,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            require_resident_key=True,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )


def verify_reg_response(credential_json, expected_challenge, expected_rp_id, expected_origin):
    # In webauthn >= 2.0.0, verify_registration_response natively accepts the JSON string
    return verify_registration_response(
        credential=credential_json,
        expected_challenge=base64url_to_bytes(expected_challenge),
        expected_rp_id=expected_rp_id,
        expected_origin=expected_origin,
    )


def generate_auth_options(rp_id):
    return generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=[],
        user_verification=UserVerificationRequirement.PREFERRED,
    )


def verify_auth_response(
    credential_json,
    expected_challenge,
    expected_rp_id,
    expected_origin,
    credential_public_key,
    credential_current_sign_count,
):
    # In webauthn >= 2.0.0, verify_authentication_response natively accepts the JSON string
    return verify_authentication_response(
        credential=credential_json,
        expected_challenge=base64url_to_bytes(expected_challenge),
        expected_rp_id=expected_rp_id,
        expected_origin=expected_origin,
        credential_public_key=base64url_to_bytes(credential_public_key),
        credential_current_sign_count=credential_current_sign_count,
        require_user_verification=True,
    )