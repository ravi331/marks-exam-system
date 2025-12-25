import streamlit as st
import pandas as pd
import numpy as np

st.set_page_config(page_title="Marks Entry System", layout="wide")

TEACHERS_FILE = "teachers.csv"
MARKS_FILE = "marks.csv"

CLASSES = {
    "XA": {"subjects": ["ENG I","ENG II","HIN","MATHS","H/C","GEO","CMR","PED"], "strength": 43},
    "XB": {"subjects": ["ENG I","ENG II","HIN/ODIA","MATHS","H/C","GEO","CMR","PED/CTA"], "strength": 43},
    "XC": {"subjects": ["ENG I","ENG II","HIN/ODIA","MATHS","PHY","CHEM","BIO","H/C","GEO","PED/CTA"], "strength": 45},
    "XD": {"subjects": ["ENG I","ENG II","HIN","MATHS","PHY","CHEM","BIO","H/C","GEO","PED"], "strength": 38},
    "XII": {"subjects": ["ENG I","ENG II","BST","CMR","ACCTS","PED","ECO"], "strength": 17}
}

EXAMS = ["Unit Test","Mock Test"]
MAX_MARKS = {"Unit Test": 20, "Mock Test": 80}

# Utilities
def load_teachers():
    return pd.read_csv(TEACHERS_FILE)

def save_teachers(df):
    df.to_csv(TEACHERS_FILE, index=False)

def load_marks():
    try:
        return pd.read_csv(MARKS_FILE)
    except:
        return pd.DataFrame(columns=["class","subject","exam_type","roll","marks","teacher_id"])

def save_marks(df):
    df.to_csv(MARKS_FILE, index=False)

def parse_assignments(subjects_str):
    if pd.isna(subjects_str) or not subjects_str:
        return []
    return [s.strip() for s in subjects_str.split(",") if s.strip()]

def class_strength(cls):
    return CLASSES.get(cls, {}).get("strength", 0)

def subjects_for_class(cls):
    return CLASSES.get(cls, {}).get("subjects", [])

def grade_from_percentage(p):
    if p >= 90: return "A++"
    if p >= 80: return "A+"
    if p >= 70: return "A"
    if p >= 60: return "B+"
    if p >= 50: return "B"
    if p >= 35: return "C"
    return "Fail"

def apply_grace_and_grade(subject_totals, max_total):
    # subject_totals: list of totals per subject (UT+Mock)
    grand_total = sum(subject_totals)
    percentage = round((grand_total / max_total)*100, 2) if max_total else 0.0

    # Check each subject: pass requires >=35; grace allowed if between 30 and 34
    grace_used = False
    adjusted = subject_totals[:]
    for i, tot in enumerate(adjusted):
        if tot < 35:
            if tot >= 30:
                adjusted[i] = 35
                grace_used = True
            else:
                return grand_total, percentage, "Fail", grace_used

    # If all subjects pass after grace, assign grade by percentage
    grade = grade_from_percentage(percentage)
    return grand_total, percentage, grade, grace_used

# Session auth
if "user" not in st.session_state:
    st.session_state.user = None
if "role" not in st.session_state:
    st.session_state.role = None

# Login
st.title("Marks Entry System")
col1, col2, col3 = st.columns([1,1,2])
with col1:
    role = st.selectbox("Login as", ["Admin","Teacher"])
with col2:
    uid = st.text_input("User ID")
    pwd = st.text_input("Password", type="password")
with col3:
    if st.button("Login"):
        teachers = load_teachers()
        user_row = teachers[(teachers["teacher_id"]==uid) & (teachers["password"]==pwd)]
        if not user_row.empty:
            st.session_state.user = uid
            st.session_state.role = role
            st.success(f"Welcome {uid} ({role})")
        else:
            st.error("Invalid credentials")

if st.session_state.user is None:
    st.info("Enter credentials to continue.")
    st.stop()

# Dashboards
def admin_dashboard():
    tabs = st.tabs([
        "Create user",
        "Assign teacher",
        "Pending assignment",
        "Uploaded marks",
        "Pending marks (Unit/Mock)",
        "Create marksheet",
        "Analysis"
    ])

    # Create user
    with tabs[0]:
        st.subheader("Create user")
        tid = st.text_input("Teacher ID")
        tpwd = st.text_input("Password")
        if st.button("Add user"):
            df = load_teachers()
            if tid == "" or tpwd == "":
                st.error("ID and password required")
            elif (df["teacher_id"]==tid).any():
                st.error("Teacher ID already exists")
            else:
                df.loc[len(df)] = [tid, tpwd, ""]
                save_teachers(df)
                st.success(f"Created user {tid}")

    # Assign teacher
    with tabs[1]:
        st.subheader("Assign teacher to class & subject")
        df = load_teachers()
        teacher_ids = [t for t in df["teacher_id"].tolist() if t != "admin"]
        tid = st.selectbox("Teacher", teacher_ids)
        cls = st.selectbox("Class", list(CLASSES.keys()))
        subj = st.selectbox("Subject", subjects_for_class(cls))
        if st.button("Assign"):
            idx = df.index[df["teacher_id"]==tid][0]
            current = parse_assignments(df.at[idx, "subjects"])
            tag = f"{cls}:{subj}"
            if tag not in [c.strip() for c in current]:
                current.append(tag)
                df.at[idx, "subjects"] = ",".join(current)
                save_teachers(df)
                st.success(f"Assigned {cls} - {subj} to {tid}")
            else:
                st.info("Already assigned")

    # Pending assignment
    with tabs[2]:
        st.subheader("Teachers with no subjects assigned")
        df = load_teachers()
        pending = df[(df["teacher_id"]!="admin") & ((df["subjects"].isna()) | (df["subjects"].str.strip()==""))]
        st.dataframe(pending[["teacher_id"]], use_container_width=True)

    # Uploaded marks
    with tabs[3]:
        st.subheader("Uploaded marks")
        mdf = load_marks()
        st.dataframe(mdf, use_container_width=True)

    # Pending marks (Unit/Mock separately)
    with tabs[4]:
        st.subheader("Pending marks by class, subject, and exam")
        mdf = load_marks()
        rows = []
        for cls, cfg in CLASSES.items():
            strength = cfg["strength"]
            for subj in cfg["subjects"]:
                for exam in EXAMS:
                    entered = mdf[(mdf["class"]==cls) & (mdf["subject"]==subj) & (mdf["exam_type"]==exam)]
                    ent = entered["roll"].nunique()
                    rows.append({
                        "Class": cls,
                        "Subject": subj,
                        "Exam": exam,
                        "Expected": strength,
                        "Entered": ent,
                        "Pending": strength - ent
                    })
        pend_df = pd.DataFrame(rows)
        st.dataframe(pend_df, use_container_width=True)

    # Create marksheet
    with tabs[5]:
        st.subheader("Class-wise marksheet (UT, Mock, Totals, Grand, %, Grade, Grace)")
        cls = st.selectbox("Select class", list(CLASSES.keys()), key="marksheet_class")
        if st.button("Generate marksheet"):
            strength = class_strength(cls)
            subjects = subjects_for_class(cls)
            mdf = load_marks()

            # Build roll-wise rows
            table_rows = []
            for roll in range(1, strength+1):
                row = {"Roll": roll}
                subject_totals = []
                max_total = len(subjects) * (MAX_MARKS["Unit Test"] + MAX_MARKS["Mock Test"])
                for subj in subjects:
                    ut = mdf[(mdf["class"]==cls) & (mdf["subject"]==subj) & (mdf["exam_type"]=="Unit Test") & (mdf["roll"]==roll)]
                    mk = mdf[(mdf["class"]==cls) & (mdf["subject"]==subj) & (mdf["exam_type"]=="Mock Test") & (mdf["roll"]==roll)]
                    ut_val = int(ut["marks"].iloc[0]) if len(ut)>0 else 0
                    mk_val = int(mk["marks"].iloc[0]) if len(mk)>0 else 0
                    tot = ut_val + mk_val
                    row[f"{subj} UT"] = ut_val
                    row[f"{subj} MOCK"] = mk_val
                    row[f"{subj} TOT"] = tot
                    subject_totals.append(tot)

                grand, per, grade, grace_used = apply_grace_and_grade(subject_totals, max_total)
                row["Grand Total"] = grand
                row["%"] = per
                row["Grade"] = grade
                row["Grace Applied"] = "Yes" if grace_used else "No"
                table_rows.append(row)

            sheet_df = pd.DataFrame(table_rows)
            st.dataframe(sheet_df, use_container_width=True)

            # Export
            st.download_button("Download marksheet CSV", data=sheet_df.to_csv(index=False), file_name=f"{cls}_marksheet.csv", mime="text/csv")

    # Analysis
    with tabs[6]:
        st.subheader("Analysis: averages and completion")
        mdf = load_marks()
        rows = []
        for cls, cfg in CLASSES.items():
            strength = cfg["strength"]
            for subj in cfg["subjects"]:
                for exam in EXAMS:
                    subset = mdf[(mdf["class"]==cls) & (mdf["subject"]==subj) & (mdf["exam_type"]==exam)]
                    avg = round(subset["marks"].astype(float).mean(), 2) if not subset.empty else 0.0
                    entered = subset["roll"].nunique()
                    completion = round((entered/strength)*100, 1) if strength else 0.0
                    rows.append({"Class":cls,"Subject":subj,"Exam":exam,"Average":avg,"Entered":entered,"Expected":strength,"Completion %":completion})
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

def teacher_dashboard():
    tabs = st.tabs(["Status", "Enter marks", "Edit marks"])

    # Status
    with tabs[0]:
        st.subheader("Assigned class-subjects & entry status")
        teachers = load_teachers()
        row = teachers[teachers["teacher_id"]==st.session_state.user].iloc[0]
        assigned = parse_assignments(row["subjects"])
        mdf = load_marks()

        data = []
        for tag in assigned:
            cls, subj = tag.split(":", 1)
            strength = class_strength(cls)
            unit_ent = mdf[(mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]=="Unit Test")&(mdf["teacher_id"]==st.session_state.user)]["roll"].nunique()
            mock_ent = mdf[(mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]=="Mock Test")&(mdf["teacher_id"]==st.session_state.user)]["roll"].nunique()
            data.append({
                "Class": cls, "Subject": subj,
                "Unit Entered": f"{unit_ent}/{strength}",
                "Mock Entered": f"{mock_ent}/{strength}"
            })
        st.dataframe(pd.DataFrame(data), use_container_width=True)

    # Enter marks
    with tabs[1]:
        st.subheader("Enter marks (roll auto-fill, validation)")
        teachers = load_teachers()
        row = teachers[teachers["teacher_id"]==st.session_state.user].iloc[0]
        assigned = parse_assignments(row["subjects"])
        if not assigned:
            st.info("No subjects assigned yet.")
        else:
            classes_assigned = sorted({tag.split(":")[0] for tag in assigned})
            cls = st.selectbox("Class", classes_assigned, key="enter_cls")
            subjects_assigned = sorted({tag.split(":")[1] for tag in assigned if tag.split(":")[0]==cls})
            subj = st.selectbox("Subject", subjects_assigned, key="enter_subj")
            exam = st.selectbox("Exam", EXAMS, key="enter_exam")
            strength = class_strength(cls)
            maxm = MAX_MARKS[exam]

            # Load existing by this teacher for convenience
            mdf = load_marks()
            existing = mdf[(mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]==exam)&(mdf["teacher_id"]==st.session_state.user)]
            existing_map = {int(r.roll): int(r.marks) for _, r in existing.iterrows()}

            cols = st.columns(4)
            entries = {}
            for roll in range(1, strength+1):
                val = existing_map.get(roll, 0)
                entries[roll] = cols[roll % 4].number_input(f"Roll {roll}", min_value=0, max_value=maxm, value=val)

            if st.button("Save marks"):
                # Overwrite behavior: remove previous by this teacher for same cls-subj-exam, then append
                mdf = mdf[~((mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]==exam)&(mdf["teacher_id"]==st.session_state.user))]
                new_rows = []
                for roll, marks in entries.items():
                    if marks is None: continue
                    new_rows.append({"class":cls,"subject":subj,"exam_type":exam,"roll":roll,"marks":int(marks),"teacher_id":st.session_state.user})
                mdf = pd.concat([mdf, pd.DataFrame(new_rows)], ignore_index=True)
                save_marks(mdf)
                st.success(f"Saved {len(new_rows)} entries")

    # Edit marks
    with tabs[2]:
        st.subheader("Edit marks (load then save)")
        teachers = load_teachers()
        row = teachers[teachers["teacher_id"]==st.session_state.user].iloc[0]
        assigned = parse_assignments(row["subjects"])
        if not assigned:
            st.info("No subjects assigned yet.")
        else:
            classes_assigned = sorted({tag.split(":")[0] for tag in assigned})
            cls = st.selectbox("Class", classes_assigned, key="edit_cls")
            subjects_assigned = sorted({tag.split(":")[1] for tag in assigned if tag.split(":")[0]==cls})
            subj = st.selectbox("Subject", subjects_assigned, key="edit_subj")
            exam = st.selectbox("Exam", EXAMS, key="edit_exam")
            strength = class_strength(cls)
            maxm = MAX_MARKS[exam]

            mdf = load_marks()
            subset = mdf[(mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]==exam)&(mdf["teacher_id"]==st.session_state.user)]
            subset_map = {int(r.roll): int(r.marks) for _, r in subset.iterrows()}

            cols = st.columns(4)
            edits = {}
            for roll in range(1, strength+1):
                val = subset_map.get(roll, 0)
                edits[roll] = cols[roll % 4].number_input(f"Roll {roll}", min_value=0, max_value=maxm, value=val)

            if st.button("Save edits"):
                # Replace entries
                mdf = mdf[~((mdf["class"]==cls)&(mdf["subject"]==subj)&(mdf["exam_type"]==exam)&(mdf["teacher_id"]==st.session_state.user))]
                new_rows = [{"class":cls,"subject":subj,"exam_type":exam,"roll":roll,"marks":int(marks),"teacher_id":st.session_state.user}
                            for roll, marks in edits.items()]
                mdf = pd.concat([mdf, pd.DataFrame(new_rows)], ignore_index=True)
                save_marks(mdf)
                st.success("Edits saved")

# Route based on role
if st.session_state.role == "Admin":
    admin_dashboard()
else:
    teacher_dashboard()