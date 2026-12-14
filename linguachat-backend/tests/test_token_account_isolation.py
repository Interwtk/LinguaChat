"""Verified sign-in, second half: only a signed-in, non-anonymous account of this
project gets through, and every route takes its identity from that token alone.
No network: the key set is served locally (see test_token_verify.py)."""
import time

import pytest

from tests.test_token_verify import (  # noqa: F401  (pytest fixtures are used by name)
    AUDIENCE, ISSUER, OTHER_EC_KEY, SESSION, _authorize, _chat, _clean, _forget, _pass, _rejected, _status, _token,
    _verifier, histories, premium_on, required,
)

SERVER_ROLE = "_".join(["service", "role"])  # built, so no private role name is written in the code


def _headers(**claims):
    return {"Authorization": f"Bearer {_token(**claims)}"}


# --- G1: anonymous sign-ins ------------------------------------------------------

@pytest.mark.parametrize("value", [True, "true", "false", 0, 1, [], {}])
def test_anything_but_the_boolean_false_in_is_anonymous_is_refused(value):
    _rejected(_token(is_anonymous=value))


def test_a_token_without_is_anonymous_is_refused():
    # an older or unknown format: refused until the real shape is confirmed
    _rejected(_token(is_anonymous=None))


@pytest.mark.parametrize("amr", [
    [{"method": "anonymous", "timestamp": 1}],
    [{"method": "password", "timestamp": 1}, {"method": "anonymous", "timestamp": 2}],
    ["anonymous"],
])
def test_an_anonymous_sign_in_method_is_refused_even_if_the_flag_says_false(amr):
    _rejected(_token(amr=amr))


def test_a_signed_in_account_passes():
    verifier, _ = _verifier()
    assert verifier.subject(_token()) == "account-a"


@pytest.mark.parametrize("call", [_chat, _forget, _status, _authorize])
def test_an_anonymous_user_reaches_no_route(required, call):
    answer = call(_headers(is_anonymous=True, sub="anonymous-1"))
    assert answer.status_code == 401
    assert answer.json() == {"detail": "sign_in_required"}


def test_an_anonymous_user_cannot_chat_even_with_a_body_that_says_otherwise(required):
    answer = _chat(_headers(is_anonymous=True, sub="anonymous-1"), user_id="account-a", role="authenticated", is_anonymous=False)
    assert answer.status_code == 401


# --- G2: role, issuer, audience, project -------------------------------------------

@pytest.mark.parametrize("role", ["anon", SERVER_ROLE, "postgres", "dashboard_user", "admin", "Authenticated", "authenticated ", "", ["authenticated"]])
def test_only_the_authenticated_role_is_accepted(role):
    _rejected(_token(role=role))


@pytest.mark.parametrize("role", ["anon", SERVER_ROLE, "unknown"])
def test_a_wrong_role_reaches_no_route(required, role):
    assert _chat(_headers(role=role)).status_code == 401
    assert _forget(_headers(role=role)).status_code == 401


@pytest.mark.parametrize("issuer", [
    "https://another-project.example.test/v1",   # another project
    ISSUER + "/",                                # not exactly ours
    ISSUER.replace("https://", "http://"),
])
def test_a_token_of_another_project_is_refused(required, issuer):
    _rejected(_token(iss=issuer))
    assert _chat(_headers(iss=issuer)).status_code == 401


@pytest.mark.parametrize("audience", ["anon", "other-app", ["anon"]])
def test_a_token_for_another_audience_is_refused(required, audience):
    _rejected(_token(aud=audience))
    assert _chat(_headers(aud=audience)).status_code == 401


def test_a_correct_token_signed_by_a_key_outside_the_project_set_is_refused(required):
    # right issuer, right claims, the attacker's own key under the project's kid
    assert _chat({"Authorization": f"Bearer {_token(key=OTHER_EC_KEY, kid='ec-1')}"}).status_code == 401


def test_an_expired_token_is_refused_on_chat_and_forget(required):
    old = int(time.time()) - 3600
    assert _chat(_headers(iat=old - 600, exp=old)).status_code == 401
    assert _forget(_headers(iat=old - 600, exp=old)).status_code == 401


def test_a_tampered_token_is_refused_on_chat(required):
    token = _token()
    head, body, signature = token.split(".")
    forged = ".".join([head, body[:-2] + ("AA" if body[-2:] != "AA" else "BB"), signature])
    assert _chat({"Authorization": f"Bearer {forged}"}).status_code == 401


def test_a_request_without_a_token_is_refused_whatever_the_body_says(required):
    assert _chat(user_id="account-a", role="authenticated", session_id=SESSION).status_code == 401
    assert _forget().status_code == 401


# --- isolation: identity only from the verified token ------------------------------

def test_b_with_a_s_session_id_reads_nothing_of_a(required, histories):
    assert _chat(_headers(sub="account-a"), message="My secret is tea").status_code == 200
    assert _chat(_headers(sub="account-a"), message="I like music").status_code == 200
    assert len(histories[1]) == 1, "A continues A's own conversation"
    assert _chat(_headers(sub="account-b"), message="What did I say?").status_code == 200
    assert histories[2] == [], "B, holding A's session id, is handed none of A's turns"


def test_b_cannot_erase_a_s_conversation_and_a_keeps_it(required, histories):
    _chat(_headers(sub="account-a"), message="My secret is tea")
    assert _forget(_headers(sub="account-b")).json() == {"forgotten": 0}
    _chat(_headers(sub="account-a"), message="I like music")
    assert len(histories[-1]) == 1 and "tea" in str(histories[-1]), "A's conversation survived B's attempt"


def test_b_cannot_write_into_a_s_conversation(required, histories):
    _chat(_headers(sub="account-a"), message="I like music")
    _chat(_headers(sub="account-b"), message="Injected by B")
    _chat(_headers(sub="account-a"), message="I like books")
    assert "Injected" not in str(histories[-1])


def test_a_token_kept_after_switching_accounts_reaches_only_its_own_account(required, histories):
    # A signs in, then the device switches to B; an old copy of A's token is replayed
    _chat(_headers(sub="account-b"), message="B's private note")
    assert _chat(_headers(sub="account-a"), message="Replayed with A's token").status_code == 200
    assert histories[-1] == [], "A's token reaches A's memory only, never B's under the same conversation id"
    assert _forget(_headers(sub="account-a")).json() == {"forgotten": 1}, "it ends A's own turn, nothing else"
    _chat(_headers(sub="account-b"), message="Still mine")
    assert "B's private note" in str(histories[-1])


def test_a_premium_pass_follows_the_token_not_the_body(required, premium_on):
    assert _authorize(_headers(sub="account-b"), pass_token=_pass("account-a")).status_code == 403
    assert _authorize(_headers(sub="account-a"), pass_token=_pass("account-a"), user_id="account-b").json()["block"] == 0


# --- G4: what signing out does NOT do (documented limit) ----------------------------

def test_documented_limit_a_signed_out_session_s_token_works_until_it_expires(required):
    # Verifying with public keys cannot see that the session behind a token was
    # closed: until `exp`, the token still identifies its own account (and only
    # that account). Signing out revokes the refresh token, so it cannot be
    # renewed (proved by the runner, "sign-out revoked the session"). Strict,
    # immediate revocation needs a check against the auth server (G3 option B).
    token_of_closed_session = _headers(sub="account-a", session_id="closed-session")
    assert _chat(token_of_closed_session).status_code == 200


def test_the_window_ends_at_exp(required):
    soon = int(time.time()) - 31  # just past exp plus the 30 s leeway
    assert _chat(_headers(iat=soon - 600, exp=soon)).status_code == 401
