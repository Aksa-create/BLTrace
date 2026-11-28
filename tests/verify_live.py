import urllib.request
import urllib.parse
import http.cookiejar
import re
import json

BASE_URL = "http://127.0.0.1:5000"

def get_opener():
    cj = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj)), cj

def extract_csrf(html):
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else None

def main():
    print("=== STARTING LIVE HTTP TESTS ON http://127.0.0.1:5000 ===")
    opener_nadia, cj_nadia = get_opener()

    # 1. Login as Nadia
    login_page = opener_nadia.open(f"{BASE_URL}/auth/login").read().decode("utf-8")
    csrf_login = extract_csrf(login_page)
    assert csrf_login, "CSRF token not found on login page"

    login_data = urllib.parse.urlencode({
        "csrf_token": csrf_login,
        "email": "mahasiswa@campuslost.test",
        "password": "DemoMahasiswa123!"
    }).encode("utf-8")

    req = urllib.request.Request(f"{BASE_URL}/auth/login", data=login_data, method="POST")
    login_res = opener_nadia.open(req)
    assert login_res.status == 200
    home_html = login_res.read().decode("utf-8")
    assert "Nadia" in home_html or "Keluar" in home_html
    print("[PASS] Login as Nadia successful")

    # 2. View Report #4 (Hardisk Toshiba, owned by User 3 Abi)
    report4_html = opener_nadia.open(f"{BASE_URL}/reports/4").read().decode("utf-8")
    assert "Hubungi Pemilik Barang" in report4_html, "Button 'Hubungi Pemilik Barang' missing on report 4"
    assert "Hardisk Toshiba" in report4_html
    assert "Al Akhtar Abidyaksa" in report4_html
    print("[PASS] Detail report 4 shows 'Hubungi Pemilik Barang' and reporter info")

    # 3. View Report #2 (Kartu mahasiswa, owned by Nadia herself)
    report2_html = opener_nadia.open(f"{BASE_URL}/reports/2").read().decode("utf-8")
    assert "Hubungi Pemilik Barang" not in report2_html, "Self-contact button should NOT appear for own report"
    assert "Laporan Milik Anda" in report2_html
    print("[PASS] Report 2 (own report) does NOT show contact button")

    # 4. Nadia clicks 'Hubungi Pemilik Barang' on report 4
    start_res = opener_nadia.open(f"{BASE_URL}/messages/start/4")
    chat_url = start_res.geturl()
    print(f"[PASS] Clicked 'Hubungi Pemilik Barang', redirected to: {chat_url}")
    assert "/messages/" in chat_url and chat_url != f"{BASE_URL}/messages/"
    chat_html = start_res.read().decode("utf-8")
    assert "Al Akhtar Abidyaksa" in chat_html
    assert "Hardisk Toshiba" in chat_html

    conv_id = re.search(r'/messages/(\d+)', chat_url).group(1)
    csrf_chat = extract_csrf(chat_html)
    assert csrf_chat, "CSRF token not found on chat page"

    # 5. Nadia sends an AJAX message
    msg_data = urllib.parse.urlencode({
        "csrf_token": csrf_chat,
        "body": "Halo mas Abi, hardisk Toshiba milikmu sempat saya lihat di lab kemarin."
    }).encode("utf-8")

    req_msg = urllib.request.Request(
        f"{BASE_URL}/messages/{conv_id}/send",
        data=msg_data,
        headers={"X-Requested-With": "fetch"},
        method="POST"
    )
    res_msg = opener_nadia.open(req_msg)
    assert res_msg.status == 200
    msg_json = json.loads(res_msg.read().decode("utf-8"))
    assert msg_json.get("success") is True
    print(f"[PASS] Message sent via AJAX successfully: ID {msg_json['message']['id']}")

    # 6. Nadia polls updates
    updates_res = opener_nadia.open(f"{BASE_URL}/messages/{conv_id}/updates?after=0")
    assert updates_res.status == 200
    updates_json = json.loads(updates_res.read().decode("utf-8"))
    assert len(updates_json) >= 1
    print(f"[PASS] Updates endpoint returned {len(updates_json)} messages")

    # 7. Check Messages Inbox (/messages/)
    inbox_html = opener_nadia.open(f"{BASE_URL}/messages/").read().decode("utf-8")
    assert "Al Akhtar Abidyaksa" in inbox_html
    assert "Hardisk Toshiba" in inbox_html
    assert "hardisk Toshiba milikmu" in inbox_html
    print("[PASS] Inbox list contains conversation with interlocutor, context, and last message snippet")

    # 8. Test duplicate prevention: clicking start again returns same conversation
    start_res2 = opener_nadia.open(f"{BASE_URL}/messages/start/4")
    assert start_res2.geturl() == chat_url
    print("[PASS] Clicking start on same report reopens existing conversation without duplicate")

    # 9. Test unauthorized access: Anonymous user is redirected to login
    opener_anon, _ = get_opener()
    res_anon = opener_anon.open(f"{BASE_URL}/messages/{conv_id}")
    assert "/auth/login" in res_anon.geturl(), "Anonymous access should redirect to login page"
    print(f"[PASS] Anonymous access properly redirected to login: {res_anon.geturl()}")

    # 10. Test unauthorized access: Logged-in user who is NOT a participant gets 403 Forbidden
    # Login as Admin (id=1), who is neither user 2 nor user 3
    opener_admin, _ = get_opener()
    login_admin_page = opener_admin.open(f"{BASE_URL}/auth/login").read().decode("utf-8")
    csrf_admin = extract_csrf(login_admin_page)
    admin_login_data = urllib.parse.urlencode({
        "csrf_token": csrf_admin,
        "email": "admin@campuslost.test",
        "password": "AdminDemo123!"
    }).encode("utf-8")
    opener_admin.open(urllib.request.Request(f"{BASE_URL}/auth/login", data=admin_login_data, method="POST"))
    try:
        opener_admin.open(f"{BASE_URL}/messages/{conv_id}")
        assert False, "Non-participant user should receive 403 Forbidden"
    except urllib.error.HTTPError as err:
        assert err.code == 403, f"Expected 403 Forbidden, got {err.code}"
        print(f"[PASS] Non-participant user access blocked with 403 Forbidden")

    print("=== ALL LIVE HTTP TESTS PASSED PERFECTLY! ===")

if __name__ == "__main__":
    main()
