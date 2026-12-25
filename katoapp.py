import streamlit as st
import hashlib
from datetime import date
from supabase import create_client

st.set_page_config(page_title="KATO FAMILY APP", layout="wide")
st.markdown("""
<style>
.stApp {background-color:#FFF0F5;}
h1 {color:#2E9E5B;}
.stButton>button {background-color:#2E9E5B; color:#FFD700; font-weight:bold; border:2px solid #D21034;}
</style>
""", unsafe_allow_html=True)
st.title("KATO FAMILY APP")

db = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SECRET_KEY"])
def pin_hash(phone, pin):
    return hashlib.sha256((phone + pin).encode()).hexdigest()
def rows(table):
    return db.table(table).select("*").execute().data or []

if "user" not in st.session_state:
    tab1, tab2 = st.tabs(["Login", "Register"])
    with tab1:
        phone = st.text_input("Phone number", key="login_phone")
        pin = st.text_input("PIN", type="password", key="login_pin")
        if st.button("Login"):
            found = db.table("app_users").select("*").eq("phone", phone).eq("pin_hash", pin_hash(phone, pin)).execute().data
            if not found:
                st.error("Wrong phone or PIN")
            elif not found[0]["approved"]:
                st.warning("Waiting for admin approval")
            else:
                st.session_state.user = found[0]
                st.rerun()
    with tab2:
        name = st.text_input("Your full name")
        phone2 = st.text_input("Phone number", key="reg_phone")
        pin2 = st.text_input("Choose PIN", type="password", key="reg_pin")
        invite = st.text_input("Family invite code", type="password")
        if st.button("Register"):
            if invite != st.secrets["INVITE_CODE"]:
                st.error("Wrong invite code")
            elif not name or not phone2 or len(pin2) < 4:
                st.error("Fill name, phone, PIN of 4+ numbers")
            else:
                is_admin = phone2 == st.secrets["ADMIN_PHONE"]
                try:
                    db.table("app_users").insert({
                        "name": name, "phone": phone2, "pin_hash": pin_hash(phone2, pin2),
                        "role": "admin" if is_admin else "member",
                        "approved": is_admin
                    }).execute()
                    st.success("Admin created, now login" if is_admin else "Registered. Wait for admin approval")
                except Exception:
                    st.error("Phone already registered")
    st.stop()

user = st.session_state.user
st.write(f"Welcome **{user['name']}** ({user['role']})")
if st.button("Logout"):
    del st.session_state.user
    st.rerun()

people = rows("people")
alive = sum(1 for p in people if p["status"] == "Alive")
st.subheader(f"Total: {len(people)} | Alive: {alive} | Deceased: {len(people)-alive}")
if people:
    st.dataframe([{
        "Name": p["name"], "Address": p["address"], "Contact": p["contact"],
        "Occupation": p["occupation"], "Mother/Father": p["parent_name"],
        "Status": p["status"], "Date of Death": p["death_date"] or ""
    } for p in people], use_container_width=True)
else:
    st.info("No people yet. Admin add KATO first.")

st.subheader("Add family member / baby")
names = [""] + [p["name"] for p in people]
with st.form("add_person", clear_on_submit=True):
    new_name = st.text_input("Name")
    address = st.text_input("Address")
    contact = st.text_input("Contact")
    occupation = st.text_input("Occupation")
    parent = st.selectbox("Mother/Father", names)
    if st.form_submit_button("Add Member Instantly"):
        if new_name:
            db.table("people").insert({
                "name": new_name, "address": address, "contact": contact,
                "occupation": occupation, "parent_name": parent,
                "status": "Alive", "added_by": user["phone"]
            }).execute()
            st.success("Added")
            st.rerun()

if user["role"] == "admin" and people:
    st.subheader("Admin only: Edit / Delete / Mark Deceased")
    selected_name = st.selectbox("Select person", [p["name"] for p in people])
    person = next(p for p in people if p["name"] == selected_name)
    e_name = st.text_input("Edit Name", person["name"])
    e_address = st.text_input("Edit Address", person["address"] or "")
    e_contact = st.text_input("Edit Contact", person["contact"] or "")
    e_occ = st.text_input("Edit Occupation", person["occupation"] or "")
    death = st.date_input("Date of Death", value=date.today())
    col1, col2, col3, col4 = st.columns(4)
    if col1.button("EDIT Selected"):
        db.table("people").update({"name": e_name, "address": e_address, "contact": e_contact, "occupation": e_occ}).eq("id", person["id"]).execute()
        st.rerun()
    if col2.button("Mark Deceased"):
        db.table("people").update({"status": "Deceased", "death_date": str(death)}).eq("id", person["id"]).execute()
        st.rerun()
    if col3.button("Mark Alive"):
        db.table("people").update({"status": "Alive", "death_date": None}).eq("id", person["id"]).execute()
        st.rerun()
    if col4.button("DELETE Selected"):
        db.table("people").delete().eq("id", person["id"]).execute()
        st.rerun()

    st.subheader("Approve new logins")
    for u in rows("app_users"):
        if not u["approved"]:
            st.write(u["name"], u["phone"])
            if st.button(f"Approve {u['phone']}"):
                db.table("app_users").update({"approved": True}).eq("id", u["id"]).execute()
                st.rerun()

st.subheader("Events")
for e in sorted(rows("events"), key=lambda x: x["event_date"]):
    status = "CLOSED" if e["event_date"] < str(date.today()) else "PENDING"
    st.write(e["event_date"], status, e["title"])
with st.form("add_event"):
    event_date = st.date_input("Event date")
    event_title = st.text_input("Event")
    if st.form_submit_button("Add Event") and event_title:
        db.table("events").insert({"event_date": str(event_date), "title": event_title, "added_by": user["phone"]}).execute()
        st.rerun()

st.subheader("Messages")
for m in rows("messages"):
    st.write(m["created_at"][:10], m["sender"], ":", m["body"])
with st.form("add_message"):
    body = st.text_input("Message / Complaint")
    if st.form_submit_button("Send Message") and body:
        db.table("messages").insert({"sender": user["name"], "body": body}).execute()
        st.rerun()
st.subheader("Photos, Videos & Documents")
media_person = st.selectbox("Belongs to", ["Family"] + [p["name"] for p in people], key="media_person")
uploaded = st.file_uploader("Upload photo, video or document", type=["jpg","jpeg","png","mp4","mov","pdf","doc","docx"], key="media_upload")
if uploaded and st.button("Upload file"):
    import time
    safe_name = uploaded.name.replace(" ", "_")
    path = f"{media_person.replace(' ', '_')}/{int(time.time())}_{safe_name}"
    db.storage.from_("family-media").upload(path, uploaded.getvalue(), {"content-type": uploaded.type})
    url = db.storage.from_("family-media").get_public_url(path)
    db.table("family_media").insert({"person_name": media_person, "file_name": uploaded.name, "file_url": url, "file_type": uploaded.type, "uploaded_by": user["name"]}).execute()
    st.success("Uploaded")
    st.rerun()

for m in reversed(rows("family_media")):
    st.write(f"**{m['person_name']}** - {m['file_name']} (by {m['uploaded_by']})")
    if m["file_type"].startswith("image"):
        st.image(m["file_url"])
    elif m["file_type"].startswith("video"):
        st.video(m["file_url"])
    else:
        st.link_button("Open document", m["file_url"])
