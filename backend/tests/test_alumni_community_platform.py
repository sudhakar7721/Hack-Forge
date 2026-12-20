import unittest

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import (
    api_session_token,
    app,
    create_alumni_post,
    create_alumni_post_comment,
    delete_alumni_post,
    join_community_group,
    list_community_groups,
    moderate_community_post,
    send_alumni_connection,
    set_alumni_post_reaction,
    update_alumni_connection,
)
from app.models import (
    Alumni,
    AlumniCommunityPost,
    AlumniConnection,
    Base,
    CommunityComment,
    CommunityGroup,
    CommunityGroupMember,
    CommunityModerationAction,
    CommunityReaction,
    Student,
    User,
)
from app.schemas import (
    CommunityCommentIn,
    CommunityConnectionIn,
    CommunityConnectionStatusIn,
    CommunityModerationIn,
    CommunityPostIn,
    CommunityReactionIn,
)


class AlumniCommunityPlatformTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()
        self.alumni = User(username="community.alumni", email="community@example.org", display_name="Community Alumni", password_hash="hash", role="alumni", active=True)
        self.peer = User(username="community.peer", email="peer@example.org", display_name="Peer Alumni", password_hash="hash", role="alumni", active=True)
        self.admin = User(username="community.admin", email="community-admin@example.org", display_name="Community Admin", password_hash="hash", role="admin", active=True)
        self.student = User(username="community.student", email="community-student@example.org", display_name="Community Student", password_hash="hash", role="student", active=True)
        self.db.add_all([self.alumni, self.peer, self.admin, self.student])
        self.db.flush()
        for user in (self.alumni, self.peer):
            student = Student(user_id=user.id, full_name=user.display_name)
            self.db.add(student)
            self.db.flush()
            self.db.add(Alumni(
                user_id=user.id,
                student_id=student.id,
                full_name=user.display_name,
                profile_visibility="Public to Alumni Community",
            ))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_post_reaction_comment_and_owner_delete(self):
        post = create_alumni_post(
            CommunityPostIn(
                title="New milestone",
                body="I completed a professional certification.",
                category="Certification",
                is_achievement=True,
            ),
            self.alumni,
            self.db,
        )
        set_alumni_post_reaction(
            post["id"],
            CommunityReactionIn(reaction_type="Celebrate"),
            self.peer,
            self.db,
        )
        duplicate_toggle = set_alumni_post_reaction(
            post["id"],
            CommunityReactionIn(reaction_type="Celebrate"),
            self.peer,
            self.db,
        )
        self.assertFalse(duplicate_toggle["reacted"])
        self.assertIsNone(self.db.scalar(select(CommunityReaction)))

        comment = create_alumni_post_comment(
            post["id"],
            CommunityCommentIn(body="Congratulations on the milestone."),
            self.peer,
            self.db,
        )
        self.assertIsNotNone(self.db.get(CommunityComment, comment["id"]))
        result = delete_alumni_post(post["id"], self.alumni, self.db)
        self.assertIn("deleted", result["message"])

    def test_connection_accept_and_reject_permissions(self):
        connection = send_alumni_connection(
            CommunityConnectionIn(recipient_id=self.peer.id),
            self.alumni,
            self.db,
        )
        with self.assertRaises(HTTPException) as wrong_recipient:
            update_alumni_connection(
                connection["id"],
                CommunityConnectionStatusIn(status="Accepted"),
                self.alumni,
                self.db,
            )
        self.assertEqual(wrong_recipient.exception.status_code, 403)
        accepted = update_alumni_connection(
            connection["id"],
            CommunityConnectionStatusIn(status="Accepted"),
            self.peer,
            self.db,
        )
        self.assertEqual(accepted["status"], "Accepted")
        self.assertIsNotNone(self.db.get(AlumniConnection, connection["id"]))

    def test_group_join_and_pending_approval(self):
        group = CommunityGroup(
            name="Data Analytics",
            description="Alumni interested in data careers.",
            interest_domain="Data Analytics",
            approval_required=True,
            created_by=self.admin.id,
        )
        self.db.add(group)
        self.db.commit()
        self.db.refresh(group)
        membership = join_community_group(group.id, self.alumni, self.db)
        self.assertEqual(membership["status"], "Pending")
        groups = list_community_groups(search="Data", user=self.alumni, db=self.db)
        self.assertEqual(groups[0]["member_count"], 0)

    def test_moderation_is_admin_only_and_audit_is_recorded(self):
        post = create_alumni_post(
            CommunityPostIn(title="Review this", body="Community update.", category="Small Win"),
            self.alumni,
            self.db,
        )
        with self.assertRaises(HTTPException) as denied:
            moderate_community_post(
                post["id"],
                CommunityModerationIn(action="Hide", note="Needs review"),
                self.student,
                self.db,
            )
        self.assertEqual(denied.exception.status_code, 403)
        moderate_community_post(
            post["id"],
            CommunityModerationIn(action="Hide", note="Needs review"),
            self.admin,
            self.db,
        )
        stored = self.db.get(AlumniCommunityPost, post["id"])
        self.assertEqual(stored.moderation_status, "Hidden")
        self.assertIsNotNone(self.db.scalar(select(CommunityModerationAction)))

    def test_http_students_cannot_create_posts(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        try:
            denied = client.post(
                "/api/alumni/community/posts",
                headers={"Authorization": f"Bearer {api_session_token(self.student)}"},
                json={"body": "I should not be allowed", "category": "Small Win"},
            )
            self.assertEqual(denied.status_code, 403)
        finally:
            app.dependency_overrides.pop(get_db, None)


if __name__ == "__main__":
    unittest.main()
