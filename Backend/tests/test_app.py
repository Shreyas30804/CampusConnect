import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app as backend_app  # noqa: E402

ORG_ID = "11111111-1111-4111-8111-111111111111"
ORG2_ID = "12121212-1212-4121-8121-121212121212"
USER_ID = "22222222-2222-4222-8222-222222222222"
USER2_ID = "33333333-3333-4333-8333-333333333333"
NEW_AUTH_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
EVENT_ID = "44444444-4444-4444-8444-444444444444"


class FakeQuery:
    def __init__(self, db, table_name):
        self.db = db
        self.table_name = table_name
        self._op = "select"
        self._payload = None
        self._filters = []
        self._limit = None

    def select(self, _cols):
        self._op = "select"
        return self

    def order(self, col, desc=False):
        self._order = col
        self._order_desc = desc
        return self

    def eq(self, col, val):
        self._filters.append((col, val))
        return self

    def limit(self, n):
        self._limit = n
        return self

    def insert(self, payload):
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def delete(self):
        self._op = "delete"
        return self

    def _matches(self, row):
        return all(row.get(col) == val for col, val in self._filters)

    def execute(self):
        rows = self.db.tables[self.table_name]
        if self._op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            if hasattr(self, "_order"):
                matched.sort(
                    key=lambda r: r.get(self._order) or "",
                    reverse=getattr(self, "_order_desc", False),
                )
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched)

        if self._op == "insert":
            row = dict(self._payload)
            row.setdefault("id", f"99999999-9999-4999-8999-{len(rows) + 1:012d}")
            rows.append(row)
            return SimpleNamespace(data=[dict(row)])

        if self._op == "update":
            updated = []
            for row in rows:
                if self._matches(row):
                    row.update(self._payload)
                    updated.append(dict(row))
            return SimpleNamespace(data=updated)

        if self._op == "delete":
            remaining = []
            removed = []
            for row in rows:
                if self._matches(row):
                    removed.append(dict(row))
                else:
                    remaining.append(row)
            self.db.tables[self.table_name] = remaining
            if self.table_name == "events" and self.db.cascade_delete:
                deleted_ids = {r["id"] for r in removed}
                self.db.tables["registrations"] = [
                    r for r in self.db.tables["registrations"] if r["event_id"] not in deleted_ids
                ]
            return SimpleNamespace(data=removed)

        raise AssertionError(f"Unsupported op: {self._op}")


class FakeRPC:
    def __init__(self, error=None, data=None):
        self.error = error
        self.data = data

    def execute(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(data=self.data)


class FakeDB:
    def __init__(self, cascade_delete=True, rpc_error=None):
        self.cascade_delete = cascade_delete
        self.rpc_error = rpc_error
        self.queried_tables = []
        self.tables = {
            "users": [
                {"id": ORG_ID, "email": "org@example.com", "role": "organizer"},
                {"id": ORG2_ID, "email": "org2@example.com", "role": "organizer"},
                {"id": USER_ID, "email": "asha@example.com", "role": "attendee"},
                {"id": USER2_ID, "email": "dev@example.com", "role": "attendee"},
            ],
            "events": [
                {
                    "id": EVENT_ID,
                    "title": "Python Workshop",
                    "capacity": 2,
                    "organizer_id": ORG_ID,
                    "status": "open",
                }
            ],
            "registrations": [
                {
                    "id": "55555555-5555-4555-8555-555555555555",
                    "event_id": EVENT_ID,
                    "user_id": USER_ID,
                    "created_at": "2026-12-01T10:00:00Z",
                }
            ],
            "announcements": [],
            "saved_events": [],
            "waitlist": [],
        }

    def table(self, name):
        self.queried_tables.append(name)
        return FakeQuery(self, name)

    def rpc(self, _name, _params):
        if self.rpc_error is not None:
            return FakeRPC(error=self.rpc_error)
        return FakeRPC(data={"id": "66666666-6666-4666-8666-666666666666"})


class FakeAuth:
    def __init__(self, users_by_token=None, refresh_result=None, signup_result=None, login_result=None, error=None):
        self.users_by_token = users_by_token or {}
        self.refresh_result = refresh_result
        self.signup_result = signup_result
        self.login_result = login_result
        self.error = error

    def get_user(self, token):
        if token in self.users_by_token:
            return SimpleNamespace(user=self.users_by_token[token])
        raise Exception("invalid token")

    def refresh_session(self, _refresh_token):
        if self.refresh_result is None:
            raise Exception("invalid refresh")
        return self.refresh_result

    def sign_up(self, _payload):
        if self.error is not None:
            raise self.error
        return self.signup_result

    def sign_in_with_password(self, _payload):
        if self.error is not None:
            raise self.error
        return self.login_result

    def sign_out(self):
        return None


class FakeAuthClient:
    def __init__(self, auth):
        self.auth = auth


class FakeAPIError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def make_auth_user(user_id, email, role="attendee", identities=None):
    return SimpleNamespace(
        id=user_id,
        email=email,
        user_metadata={"role": role},
        identities=identities if identities is not None else [SimpleNamespace(id="id-1")],
    )


def make_session(access="access-tok", refresh="refresh-tok", expires_in=3600):
    return SimpleNamespace(access_token=access, refresh_token=refresh, expires_in=expires_in)


class CampusConnectApiTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDB()
        backend_app._rate_buckets.clear()
        self.client = backend_app.app.test_client()
        self.default_auth = FakeAuth(
            users_by_token={
                "org-token": make_auth_user(ORG_ID, "org@example.com", "organizer"),
                "org2-token": make_auth_user(ORG2_ID, "org2@example.com", "organizer"),
                "user-token": make_auth_user(USER_ID, "asha@example.com", "attendee"),
                "user2-token": make_auth_user(USER2_ID, "dev@example.com", "attendee"),
                "user3-token": make_auth_user("88888888-8888-4888-8888-888888888888", "third@example.com", "attendee"),
            }
        )

    def _patched(self, *, db=None, auth=None, has_write_key=False):
        target = db or self.db
        auth_obj = auth or self.default_auth
        return (
            patch.object(backend_app, "supabase", target),
            patch.object(backend_app, "write_supabase", target),
            patch.object(backend_app, "HAS_WRITE_KEY", has_write_key),
            patch.object(backend_app, "_new_auth_client", lambda: FakeAuthClient(auth_obj)),
        )

    def _bearer(self, token):
        return {"Authorization": f"Bearer {token}"}

    def test_health_and_frontend_served(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("auth_enabled", body)

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"CampusConnect", home.data)
        home.close()

    def test_protected_endpoints_require_auth(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            self.assertEqual(self.client.get("/api/users").status_code, 401)
            self.assertEqual(self.client.get("/api/events").status_code, 401)
            self.assertEqual(
                self.client.post("/api/events", json={"title": "Test", "capacity": 5}).status_code, 401
            )
            self.assertEqual(self.client.post(f"/api/events/{EVENT_ID}/register").status_code, 401)

    def test_signup_creates_profile_and_sets_cookies(self):
        auth_user = make_auth_user(NEW_AUTH_ID, "new@campus.edu", "organizer")
        auth = FakeAuth(signup_result=SimpleNamespace(user=auth_user, session=make_session()))
        p1, p2, p3, p4 = self._patched(auth=auth)
        with p1, p2, p3, p4:
            res = self.client.post(
                "/api/auth/signup",
                json={"email": "new@campus.edu", "password": "password123", "role": "organizer"},
            )
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertFalse(data["requires_confirmation"])
        self.assertEqual(data["user"]["role"], "organizer")
        set_cookies = " ".join(res.headers.getlist("Set-Cookie"))
        self.assertIn("cc_access_token=", set_cookies)
        self.assertIn("HttpOnly", set_cookies)

    def test_signup_with_email_confirmation_required(self):
        auth_user = make_auth_user(NEW_AUTH_ID, "confirm@campus.edu", "attendee")
        auth = FakeAuth(signup_result=SimpleNamespace(user=auth_user, session=None))
        p1, p2, p3, p4 = self._patched(auth=auth)
        with p1, p2, p3, p4:
            res = self.client.post(
                "/api/auth/signup",
                json={"email": "confirm@campus.edu", "password": "password123", "role": "attendee"},
            )
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.get_json()["requires_confirmation"])

    def test_signup_rejects_existing_demo_email(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.post(
                "/api/auth/signup",
                json={"email": "asha@example.com", "password": "password123", "role": "attendee"},
            )
        self.assertEqual(res.status_code, 409)

    def test_login_and_logout_manage_cookies(self):
        auth_user = make_auth_user(ORG_ID, "org@example.com", "organizer")
        auth = FakeAuth(login_result=SimpleNamespace(user=auth_user, session=make_session()))
        p1, p2, p3, p4 = self._patched(auth=auth)
        with p1, p2, p3, p4:
            login_res = self.client.post(
                "/api/auth/login",
                json={"email": "org@example.com", "password": "secret"},
            )
            self.assertEqual(login_res.status_code, 200)
            self.assertEqual(login_res.get_json()["user"]["id"], ORG_ID)
            self.assertIn("cc_access_token=", " ".join(login_res.headers.getlist("Set-Cookie")))

            logout_res = self.client.post("/api/auth/logout")
            self.assertEqual(logout_res.status_code, 200)
            self.assertIn("Max-Age=0", " ".join(logout_res.headers.getlist("Set-Cookie")))

    def test_refresh_token_rotates_cookies(self):
        refreshed_user = make_auth_user(USER_ID, "asha@example.com", "attendee")
        auth = FakeAuth(
            users_by_token={},
            refresh_result=SimpleNamespace(
                user=refreshed_user,
                session=make_session(access="new-access", refresh="new-refresh"),
            ),
        )
        p1, p2, p3, p4 = self._patched(auth=auth)
        with p1, p2, p3, p4:
            self.client.set_cookie("cc_access_token", "expired-tok")
            self.client.set_cookie("cc_refresh_token", "valid-refresh")
            res = self.client.get("/api/auth/me")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["user"]["id"], USER_ID)
        self.assertIn("new-access", " ".join(res.headers.getlist("Set-Cookie")))

    def test_api_users_queries_only_users_table(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.get("/api/users", headers=self._bearer("user-token"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.db.queried_tables, ["users", "users"])

    def test_api_events_computes_effective_status(self):
        self.db.tables["events"][0]["capacity"] = 1
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.get("/api/events", headers=self._bearer("user-token"))
        self.assertEqual(res.status_code, 200)
        event = res.get_json()["events"][0]
        self.assertEqual(event["effective_status"], "full")
        self.assertEqual(event["spots_left"], 0)
        self.assertEqual(event["registered_count"], 1)

    def test_create_event_rejects_boolean_and_fractional_capacity(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            for bad_cap in (True, False, 5.5, 0, 10001, "abc"):
                res = self.client.post(
                    "/api/events",
                    json={"title": "Valid Title", "capacity": bad_cap},
                    headers=self._bearer("org-token"),
                )
                self.assertEqual(res.status_code, 422, f"Expected 422 for capacity={bad_cap!r}")

    def test_create_event_rejects_attendee_role(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.post(
                "/api/events",
                json={"title": "Valid Title", "capacity": 10},
                headers=self._bearer("user-token"),
            )
        self.assertEqual(res.status_code, 403)

    def test_update_and_delete_event_enforce_ownership(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            patch_res = self.client.patch(
                f"/api/events/{EVENT_ID}",
                json={"title": "Hijacked"},
                headers=self._bearer("org2-token"),
            )
            self.assertEqual(patch_res.status_code, 403)

            del_res = self.client.delete(
                f"/api/events/{EVENT_ID}",
                headers=self._bearer("org2-token"),
            )
            self.assertEqual(del_res.status_code, 403)

    def test_update_event_prevents_capacity_below_registrations(self):
        self.db.tables["registrations"].append(
            {
                "id": "77777777-7777-4777-8777-777777777777",
                "event_id": EVENT_ID,
                "user_id": USER2_ID,
                "created_at": "2026-12-01T11:00:00Z",
            }
        )
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.patch(
                f"/api/events/{EVENT_ID}",
                json={"capacity": 1},
                headers=self._bearer("org-token"),
            )
        self.assertEqual(res.status_code, 409)

    def test_register_prevents_duplicate_and_full_and_uses_session_user(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            dup = self.client.post(
                f"/api/events/{EVENT_ID}/register",
                json={"user_id": USER2_ID},  # ignored in favor of session user
                headers=self._bearer("user-token"),
            )
            self.assertEqual(dup.status_code, 409)

            ok = self.client.post(
                f"/api/events/{EVENT_ID}/register",
                headers=self._bearer("user2-token"),
            )
            self.assertEqual(ok.status_code, 201)

            full = self.client.post(
                f"/api/events/{EVENT_ID}/register",
                headers=self._bearer("user3-token"),
            )
            self.assertEqual(full.status_code, 409)

    def test_unregister_blocks_cancelling_another_users_spot(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            forbidden = self.client.delete(
                f"/api/events/{EVENT_ID}/register/{USER_ID}",
                headers=self._bearer("user2-token"),
            )
            self.assertEqual(forbidden.status_code, 403)

            own = self.client.delete(
                f"/api/events/{EVENT_ID}/register",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(own.status_code, 200)

    def test_register_uses_rpc_when_write_key_present_and_falls_back_if_missing(self):
        db = FakeDB(rpc_error=FakeAPIError("PGRST202", "Could not find the function"))
        p1, p2, p3, p4 = self._patched(db=db, has_write_key=True)
        with p1, p2, p3, p4:
            res = self.client.post(
                f"/api/events/{EVENT_ID}/register",
                headers=self._bearer("user2-token"),
            )
        self.assertEqual(res.status_code, 201)

    def test_delete_event_cascades_for_owner(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.delete(f"/api/events/{EVENT_ID}", headers=self._bearer("org-token"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.db.tables["events"], [])
        self.assertEqual(self.db.tables["registrations"], [])

    def test_db_error_maps_codes(self):
        with backend_app.app.app_context():
            _, code = backend_app._db_error(FakeAPIError("23505", "duplicate key"))
            self.assertEqual(code, 409)
            _, code2 = backend_app._db_error(FakeAPIError("22P02", "invalid input syntax"))
            self.assertEqual(code2, 400)
            _, code3 = backend_app._db_error(FakeAPIError("42501", "row-level security"))
            self.assertEqual(code3, 403)

    def test_organizer_can_post_view_and_delete_announcements(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            post_res = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "Room moved to Hall B!"},
                headers=self._bearer("org-token"),
            )
            self.assertEqual(post_res.status_code, 201)
            ann_id = post_res.get_json()["announcement"]["id"]

            # Registered participant sees it in event chatbox and global inbox
            ev_res = self.client.get(
                f"/api/events/{EVENT_ID}/announcements",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(ev_res.status_code, 200)
            self.assertEqual(len(ev_res.get_json()["announcements"]), 1)
            self.assertFalse(ev_res.get_json()["can_post"])

            inbox_res = self.client.get("/api/announcements", headers=self._bearer("user-token"))
            self.assertEqual(inbox_res.status_code, 200)
            self.assertEqual(inbox_res.get_json()["announcements"][0]["message"], "Room moved to Hall B!")

            # Organizer can delete it
            del_res = self.client.delete(
                f"/api/events/{EVENT_ID}/announcements/{ann_id}",
                headers=self._bearer("org-token"),
            )
            self.assertEqual(del_res.status_code, 200)
            self.assertEqual(self.db.tables["announcements"], [])

    def test_announcement_permissions_and_validation(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            # Attendee cannot post
            att_post = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "Hello"},
                headers=self._bearer("user-token"),
            )
            self.assertEqual(att_post.status_code, 403)

            # Different organizer cannot post
            other_org_post = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "Hello"},
                headers=self._bearer("org2-token"),
            )
            self.assertEqual(other_org_post.status_code, 403)

            # Unregistered attendee cannot read event announcements
            unreg_get = self.client.get(
                f"/api/events/{EVENT_ID}/announcements",
                headers=self._bearer("user2-token"),
            )
            self.assertEqual(unreg_get.status_code, 403)

            # Empty and oversized messages rejected
            empty_res = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "   "},
                headers=self._bearer("org-token"),
            )
            self.assertEqual(empty_res.status_code, 422)
            big_res = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "x" * 1001},
                headers=self._bearer("org-token"),
            )
            self.assertEqual(big_res.status_code, 422)

    def test_missing_announcements_table_degrades_gracefully(self):
        class MissingTableDB(FakeDB):
            def table(self, name):
                if name == "announcements":
                    class MissingQuery:
                        def select(self, *_a): return self
                        def eq(self, *_a): return self
                        def order(self, *_a, **_kw): return self
                        def limit(self, *_a): return self
                        def insert(self, *_a): return self
                        def execute(self):
                            raise FakeAPIError("PGRST205", "Could not find the table 'public.announcements'")
                    return MissingQuery()
                return super().table(name)

        db = MissingTableDB()
        p1, p2, p3, p4 = self._patched(db=db)
        with p1, p2, p3, p4:
            ev_res = self.client.get("/api/events", headers=self._bearer("user-token"))
            self.assertEqual(ev_res.status_code, 200)
            self.assertFalse(ev_res.get_json()["events"][0]["announcements_ready"])

            inbox_res = self.client.get("/api/announcements", headers=self._bearer("user-token"))
            self.assertEqual(inbox_res.status_code, 200)
            self.assertFalse(inbox_res.get_json()["announcements_ready"])

            post_res = self.client.post(
                f"/api/events/{EVENT_ID}/announcements",
                json={"message": "Hello"},
                headers=self._bearer("org-token"),
            )
            self.assertEqual(post_res.status_code, 503)

    def test_announcements_reads_use_service_client_when_rls_blocks_anon(self):
        class AnonBlockedDB(FakeDB):
            def table(self, name):
                if name == "announcements":
                    class EmptyQuery:
                        def select(self, *_a): return self
                        def eq(self, *_a): return self
                        def order(self, *_a, **_kw): return self
                        def limit(self, *_a): return self
                        def execute(self):
                            return SimpleNamespace(data=[])
                    return EmptyQuery()
                return super().table(name)

        service_db = FakeDB()
        service_db.tables["announcements"].append(
            {
                "id": "abababab-abab-4aba-8aba-abababababab",
                "event_id": EVENT_ID,
                "author_id": ORG_ID,
                "message": "Visible via service client",
                "created_at": "2026-12-30T13:00:00Z",
            }
        )
        anon_db = AnonBlockedDB()
        with (
            patch.object(backend_app, "supabase", anon_db),
            patch.object(backend_app, "write_supabase", service_db),
            patch.object(backend_app, "HAS_WRITE_KEY", True),
            patch.object(backend_app, "_new_auth_client", lambda: FakeAuthClient(self.default_auth)),
        ):
            inbox_res = self.client.get("/api/announcements", headers=self._bearer("user-token"))
            self.assertEqual(inbox_res.status_code, 200)
            self.assertEqual(len(inbox_res.get_json()["announcements"]), 1)

            ev_res = self.client.get(
                f"/api/events/{EVENT_ID}/announcements",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(ev_res.status_code, 200)
            self.assertEqual(len(ev_res.get_json()["announcements"]), 1)

    def test_event_metadata_validation_and_persistence(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            bad_cat = self.client.post(
                "/api/events",
                json={"title": "Bad Cat Event", "capacity": 10, "category": "InvalidCat"},
                headers=self._bearer("org-token"),
            )
            self.assertEqual(bad_cat.status_code, 422)

            bad_dates = self.client.post(
                "/api/events",
                json={
                    "title": "Backwards Dates",
                    "capacity": 10,
                    "starts_at": "2026-12-31T18:00:00Z",
                    "ends_at": "2026-12-31T17:00:00Z",
                },
                headers=self._bearer("org-token"),
            )
            self.assertEqual(bad_dates.status_code, 422)

            ok = self.client.post(
                "/api/events",
                json={
                    "title": "Design Jam",
                    "capacity": 30,
                    "category": "workshop",
                    "location": "Student Union, Room 204",
                    "description": "Bring a laptop!",
                    "starts_at": "2026-12-31T18:30:00Z",
                    "ends_at": "2026-12-31T20:00:00Z",
                },
                headers=self._bearer("org-token"),
            )
            self.assertEqual(ok.status_code, 201)
            created = ok.get_json()["event"]
            self.assertEqual(created["category"], "Workshop")
            self.assertEqual(created["location"], "Student Union, Room 204")

    def test_save_and_unsave_event(self):
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            save_res = self.client.post(
                f"/api/events/{EVENT_ID}/save",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(save_res.status_code, 201)

            feed = self.client.get("/api/events", headers=self._bearer("user-token"))
            self.assertTrue(feed.get_json()["events"][0]["is_saved"])

            unsave_res = self.client.delete(
                f"/api/events/{EVENT_ID}/save",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(unsave_res.status_code, 200)
            feed2 = self.client.get("/api/events", headers=self._bearer("user-token"))
            self.assertFalse(feed2.get_json()["events"][0]["is_saved"])

    def test_waitlist_join_and_auto_promote_on_cancel(self):
        # Fill the event (capacity 2: USER_ID already registered, add USER2_ID)
        self.db.tables["registrations"].append(
            {
                "id": "77777777-7777-4777-8777-777777777777",
                "event_id": EVENT_ID,
                "user_id": USER2_ID,
                "created_at": "2026-12-01T11:00:00Z",
            }
        )
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            wl_res = self.client.post(
                f"/api/events/{EVENT_ID}/waitlist",
                headers=self._bearer("user3-token"),
            )
            self.assertEqual(wl_res.status_code, 201)
            self.assertEqual(wl_res.get_json()["position"], 1)

            # USER_ID cancels -> USER3_ID should be automatically promoted
            cancel_res = self.client.delete(
                f"/api/events/{EVENT_ID}/register",
                headers=self._bearer("user-token"),
            )
            self.assertEqual(cancel_res.status_code, 200)
            self.assertTrue(cancel_res.get_json()["promoted_from_waitlist"])
            reg_user_ids = {r["user_id"] for r in self.db.tables["registrations"]}
            self.assertIn("88888888-8888-4888-8888-888888888888", reg_user_ids)
            self.assertEqual(self.db.tables["waitlist"], [])

    def test_calendar_ics_export(self):
        self.db.tables["events"][0]["starts_at"] = "2026-12-31T18:30:00+00:00"
        self.db.tables["events"][0]["location"] = "Room 204, Union"
        self.db.tables["events"][0]["description"] = "Hands-on session"
        p1, p2, p3, p4 = self._patched()
        with p1, p2, p3, p4:
            res = self.client.get(
                f"/api/events/{EVENT_ID}/calendar.ics",
                headers=self._bearer("user-token"),
            )
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/calendar", res.content_type)
        body = res.data.decode("utf-8")
        self.assertIn("BEGIN:VEVENT", body)
        self.assertIn("DTSTART:20261231T183000Z", body)
        self.assertIn("DTEND:20261231T193000Z", body)
        self.assertIn("LOCATION:Room 204\\, Union", body)

    def test_missing_sprint_tables_degrade_gracefully(self):
        class MissingSprintDB(FakeDB):
            def table(self, name):
                if name in {"saved_events", "waitlist"}:
                    class MissingQuery:
                        def select(self, *_a): return self
                        def eq(self, *_a): return self
                        def order(self, *_a, **_kw): return self
                        def limit(self, *_a): return self
                        def insert(self, *_a): return self
                        def delete(self, *_a): return self
                        def execute(self):
                            raise FakeAPIError("PGRST205", f"Could not find the table 'public.{name}'")
                    return MissingQuery()
                return super().table(name)

        db = MissingSprintDB()
        p1, p2, p3, p4 = self._patched(db=db)
        with p1, p2, p3, p4:
            feed = self.client.get("/api/events", headers=self._bearer("user-token"))
            self.assertEqual(feed.status_code, 200)
            ev = feed.get_json()["events"][0]
            self.assertFalse(ev["saved_ready"])
            self.assertFalse(ev["waitlist_ready"])
            save_res = self.client.post(f"/api/events/{EVENT_ID}/save", headers=self._bearer("user-token"))
            self.assertEqual(save_res.status_code, 503)

    def test_security_headers_and_hsts_when_secure(self):
        res = self.client.get("/health")
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(res.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertNotIn("Strict-Transport-Security", res.headers)

        with patch.dict("os.environ", {"FLASK_COOKIE_SECURE": "1"}):
            p1, p2, p3, p4 = self._patched()
            with p1, p2, p3, p4:
                api_res = self.client.get("/api/auth/me")
            self.assertEqual(api_res.headers.get("Cache-Control"), "no-store")
            self.assertIn("max-age=", api_res.headers.get("Strict-Transport-Security", ""))

    def test_organizer_invite_code_gate(self):
        auth_user = make_auth_user(NEW_AUTH_ID, "orgnew@campus.edu", "organizer")
        auth = FakeAuth(signup_result=SimpleNamespace(user=auth_user, session=make_session()))
        p1, p2, p3, p4 = self._patched(auth=auth)
        with patch.dict("os.environ", {"ORGANIZER_INVITE_CODE": "CLUB-2026"}), p1, p2, p3, p4:
            health = self.client.get("/health").get_json()
            self.assertTrue(health["organizer_invite_required"])

            missing = self.client.post(
                "/api/auth/signup",
                json={"email": "orgnew@campus.edu", "password": "password123", "role": "organizer"},
            )
            self.assertEqual(missing.status_code, 403)

            wrong = self.client.post(
                "/api/auth/signup",
                json={
                    "email": "orgnew@campus.edu",
                    "password": "password123",
                    "role": "organizer",
                    "invite_code": "WRONG",
                },
            )
            self.assertEqual(wrong.status_code, 403)

            ok = self.client.post(
                "/api/auth/signup",
                json={
                    "email": "orgnew@campus.edu",
                    "password": "password123",
                    "role": "organizer",
                    "invite_code": "CLUB-2026",
                },
            )
            self.assertEqual(ok.status_code, 201)

    def test_login_rate_limiting(self):
        auth = FakeAuth(error=Exception("Invalid login credentials"))
        p1, p2, p3, p4 = self._patched(auth=auth)
        with p1, p2, p3, p4:
            for _ in range(20):
                res = self.client.post(
                    "/api/auth/login",
                    json={"email": "a@campus.edu", "password": "wrong"},
                )
                self.assertEqual(res.status_code, 401)
            blocked = self.client.post(
                "/api/auth/login",
                json={"email": "a@campus.edu", "password": "wrong"},
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("Retry-After", blocked.headers)

    def test_email_masking_protects_other_users(self):
        p1, p2, p3, p4 = self._patched()
        with patch.dict("os.environ", {"SHOW_PUBLIC_EMAILS": "0"}), p1, p2, p3, p4:
            # Non-owner attendee sees their own full email, other users masked
            users_res = self.client.get("/api/users", headers=self._bearer("user2-token"))
            emails = {u["id"]: u["email"] for u in users_res.get_json()["users"]}
            self.assertEqual(emails[USER2_ID], "dev@example.com")
            self.assertEqual(emails[USER_ID], "a•••@example.com")

            # Event owner sees full attendee email in their own event
            org_feed = self.client.get("/api/events", headers=self._bearer("org-token"))
            org_att_email = org_feed.get_json()["events"][0]["attendees"][0]["email"]
            self.assertEqual(org_att_email, "asha@example.com")

            # Non-owner attendee sees other attendee email masked
            other_feed = self.client.get("/api/events", headers=self._bearer("user2-token"))
            other_att_email = other_feed.get_json()["events"][0]["attendees"][0]["email"]
            self.assertEqual(other_att_email, "a•••@example.com")


if __name__ == "__main__":
    unittest.main()
