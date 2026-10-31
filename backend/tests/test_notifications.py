import uuid
import pytest
from app.services.notification_service import NotificationService


def test_notifications_unauthorized(client):
    """Calling notification endpoints without authentication returns 401."""
    res = client.get("/api/v1/notifications")
    assert res.status_code == 401

    res = client.get("/api/v1/notifications/unread-count")
    assert res.status_code == 401

    random_id = str(uuid.uuid4())
    res = client.patch(f"/api/v1/notifications/{random_id}/read")
    assert res.status_code == 401

    res = client.patch("/api/v1/notifications/read-all")
    assert res.status_code == 401

    res = client.delete(f"/api/v1/notifications/{random_id}")
    assert res.status_code == 401


def test_notifications_lifecycle_and_crud(client, db_session):
    """Test full notifications lifecycle: list, pagination, mark read, mark all read, and delete."""
    # 1. Register User A
    user_a_email = "notif_user_a@example.com"
    client.post("/api/v1/auth/register", json={
        "email": user_a_email,
        "password": "Password123!",
        "full_name": "Notif User A"
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": user_a_email,
        "password": "Password123!"
    }).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Get initial notifications (auto-seeded)
    list_res = client.get("/api/v1/notifications", headers=headers_a)
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total_items"] == 3
    assert data["unread_count"] == 2
    assert len(data["items"]) == 3
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["total_pages"] == 1

    # Check first item schema
    first_item = data["items"][0]
    assert "id" in first_item
    assert "user_id" in first_item
    assert "title" in first_item
    assert "content" in first_item
    assert "type" in first_item
    assert "is_read" in first_item
    assert "metadata" in first_item
    assert "created_at" in first_item

    # 3. Test unread count endpoint
    unread_res = client.get("/api/v1/notifications/unread-count", headers=headers_a)
    assert unread_res.status_code == 200
    assert unread_res.json()["unread_count"] == 2

    # 4. Test unread_only query filter
    unread_list_res = client.get("/api/v1/notifications?unread_only=true", headers=headers_a)
    assert unread_list_res.status_code == 200
    unread_data = unread_list_res.json()
    assert unread_data["total_items"] == 2
    assert all(item["is_read"] is False for item in unread_data["items"])

    # 5. Mark single notification as read
    target_id = unread_data["items"][0]["id"]
    read_res = client.patch(f"/api/v1/notifications/{target_id}/read", headers=headers_a)
    assert read_res.status_code == 200
    read_data = read_res.json()
    assert read_data["id"] == target_id
    assert read_data["is_read"] is True
    assert read_data["read_at"] is not None
    assert "Notification marked as read" in read_data["message"]

    # Verify unread count decreased to 1
    unread_res2 = client.get("/api/v1/notifications/unread-count", headers=headers_a)
    assert unread_res2.json()["unread_count"] == 1

    # 6. Mark all remaining as read
    read_all_res = client.patch("/api/v1/notifications/read-all", headers=headers_a)
    assert read_all_res.status_code == 200
    read_all_data = read_all_res.json()
    assert read_all_data["updated_count"] == 1
    assert "All notifications marked as read" in read_all_data["message"]

    # Verify unread count is now 0
    unread_res3 = client.get("/api/v1/notifications/unread-count", headers=headers_a)
    assert unread_res3.json()["unread_count"] == 0

    # 7. Delete single notification
    delete_res = client.delete(f"/api/v1/notifications/{target_id}", headers=headers_a)
    assert delete_res.status_code == 200
    assert "Notification deleted successfully" in delete_res.json()["message"]

    # Verify total_items decreased to 2
    list_after_del = client.get("/api/v1/notifications", headers=headers_a).json()
    assert list_after_del["total_items"] == 2
    assert all(item["id"] != target_id for item in list_after_del["items"])

    # Deleting again returns 404
    delete_again = client.delete(f"/api/v1/notifications/{target_id}", headers=headers_a)
    assert delete_again.status_code == 404


def test_notifications_multi_tenant_isolation(client):
    """User B cannot view, mark read, or delete User A's notifications."""
    # Register User A
    user_a_email = "user_alpha@example.com"
    client.post("/api/v1/auth/register", json={
        "email": user_a_email,
        "password": "Password123!",
        "full_name": "User Alpha"
    })
    token_a = client.post("/api/v1/auth/login", json={
        "email": user_a_email,
        "password": "Password123!"
    }).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register User B
    user_b_email = "user_beta@example.com"
    client.post("/api/v1/auth/register", json={
        "email": user_b_email,
        "password": "Password123!",
        "full_name": "User Beta"
    })
    token_b = client.post("/api/v1/auth/login", json={
        "email": user_b_email,
        "password": "Password123!"
    }).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Fetch User A's notifications to get an ID
    list_a = client.get("/api/v1/notifications", headers=headers_a).json()
    notif_a_id = list_a["items"][0]["id"]

    # User B attempts to mark User A's notification as read -> 404
    hack_read = client.patch(f"/api/v1/notifications/{notif_a_id}/read", headers=headers_b)
    assert hack_read.status_code == 404

    # User B attempts to delete User A's notification -> 404
    hack_del = client.delete(f"/api/v1/notifications/{notif_a_id}", headers=headers_b)
    assert hack_del.status_code == 404

    # User B's notifications list only contains User B's items
    list_b = client.get("/api/v1/notifications", headers=headers_b).json()
    assert all(item["id"] != notif_a_id for item in list_b["items"])

