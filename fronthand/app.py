import streamlit as st
import requests
import graphviz as gv

BACKEND = "http://localhost:5000"

# -------------------- THEME TOGGLE --------------------
if "theme" not in st.session_state:
    st.session_state.theme = "dark"

def apply_theme(theme: str):
    if theme == "light":
        st.markdown("""
            <style>
            .stApp { background-color: #f7f7f9; color: #111; }
            .stTextInput > div > div > input { background: #fff !important; color: #111; }
            .stButton > button { background: #2b6cb0; color: white; border-radius: 8px; }
            .stExpander { background: #fff; border: 1px solid #ddd; color: #111; }
            .stMetric > div { color: #111; }
            </style>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
            <style>
            .stApp { background-color: #0d0f14; color: #eaecef; }
            .stTextInput > div > div > input { background: #1c1f27 !important; color: #eaecef; }
            .stButton > button { background: #e11d48; color: white; border-radius: 8px; }
            .stExpander { background: #1c1f27; border: 1px solid #444; color: #eaecef; }
            .stMetric > div { color: #eaecef; }
            </style>
        """, unsafe_allow_html=True)

theme_choice = st.toggle("🌗 Light mode", value=(st.session_state.theme == "light"))
st.session_state.theme = "light" if theme_choice else "dark"
apply_theme(st.session_state.theme)

st.title("🤖 Intelectra – AI Interview Prep Chatbot")

# -------------------- TABS --------------------
tab_q, tab_r, tab_resume = st.tabs(["💬 Questions", "🗺️ Roadmap", "📄 Resume Analyzer"])

# ============== QUESTIONS TAB ==============
with tab_q:
    st.caption("Ask your question (e.g., *Show me Amazon SDE questions*). You can also select below.")
    user_input = st.text_input("Your query")

    # Optional selectors populated from backend
    try:
        catalog = requests.get(f"{BACKEND}/catalog", timeout=10).json()
        companies = sorted(set(item["company"] for item in catalog))
        roles_by_company = {c: sorted(set(item["role"] for item in catalog if item["company"] == c)) for c in companies}
        sections_by_company_role = {}
        for item in catalog:
            key = f"{item['company']}_{item['role']}"
            sections_by_company_role[key] = item["sections"]
    except Exception as e:
        st.error(f"Failed to fetch catalog: {e}")
        catalog, companies, roles_by_company, sections_by_company_role = [], [], {}, {}

    ccol, rcol, scol = st.columns(3)
    with ccol:
        company_sel = st.selectbox("Company", [""] + companies, key="company_select")
    with rcol:
        role_options = roles_by_company.get(company_sel, [])
        role_sel = st.selectbox("Role", [""] + role_options, key="role_select")
    with scol:
        section_key = f"{company_sel}_{role_sel}" if company_sel and role_sel else None
        section_options = sorted(sections_by_company_role.get(section_key, [])) if section_key else []
        section_sel = st.selectbox("Section", [""] + section_options, key="section_select")

    if st.button("Get Questions", key="get_questions_button"):
        with st.spinner("Analyzing..."):
            company = company_sel
            role = role_sel
            section = section_sel
            if not (company and role) and user_input:
                try:
                    data = requests.post(f"{BACKEND}/analyze", json={"message": user_input}, timeout=15).json()
                    company = company or data.get("company")
                    role = role or data.get("role")
                except Exception as e:
                    st.error(f"Analysis failed: {e}")
            if not (company and role):
                st.warning("Couldn’t identify both company and role. Please use the selectors above.")
            else:
                try:
                    params = {"company": company, "role": role}
                    if section:
                        params["section"] = section
                    res = requests.get(f"{BACKEND}/get_questions", params=params, timeout=15)
                    if res.status_code == 200:
                        payload = res.json()
                        st.subheader(f"📋 {company} – {role} Interview Questions")
                        for sec, items in payload.items():
                            with st.expander(f"**{sec} Questions**", expanded=False):
                                for item in items:
                                    if "link" in item:
                                        st.markdown(f"- [{item['title']}]({item['link']})")
                                    elif "question" in item:
                                        with st.expander(f"**Q:** {item['question']}", expanded=False):
                                            st.write(f"**A:** {item['answer']}")
                    else:
                        st.error(res.json().get("error", "No questions found."))
                except Exception as e:
                    st.error(f"Failed to fetch questions: {e}")

# ============== ROADMAP TAB ==============
with tab_r:
    st.caption("Pick a role and (optionally) level to see the roadmap.")
    role_choice = st.selectbox("Role", ["SDE", "Data Scientist", "Data Engineer", "Business Analyst", "QA Engineer"], key="role_roadmap")
    level_choice = st.selectbox("Level", ["", "Beginner", "Intermediate"], key="level_roadmap")

    if st.button("Show Roadmap", key="show_roadmap_button"):
        with st.spinner("Generating roadmap..."):
            params = {"role": role_choice}
            if level_choice:
                params["level"] = level_choice
            try:
                res = requests.get(f"{BACKEND}/get_roadmap", params=params, timeout=15)
                if res.status_code == 200:
                    data = res.json()
                    st.subheader(f"🗺️ {role_choice} Roadmap")

                    # Generate flowchart
                    def generate_roadmap_flowchart(roadmap_data):
                        dot = gv.Digraph(comment='Roadmap')
                        dot.attr(rankdir='TB', bgcolor='transparent')
                        prev_node = None
                        for lvl, weeks in roadmap_data.items():
                            level_node = f"level_{lvl}"
                            dot.node(level_node, lvl, shape='folder', fillcolor='#ADD8E6' if st.session_state.theme == "light" else '#4682B4', style='filled')
                            if prev_node:
                                dot.edge(prev_node, level_node, style='dashed')
                            prev_node = level_node
                            for week, tasks in weeks.items():
                                task_str = '\\n'.join(tasks)
                                week_node = f"{lvl}_{week}"
                                dot.node(week_node, f"{week}\\n{task_str}", shape='note', fillcolor='#90EE90' if st.session_state.theme == "light" else '#228B22', style='filled')
                                dot.edge(level_node, week_node)
                        return dot

                    dot = generate_roadmap_flowchart(data)
                    st.graphviz_chart(dot)

                    # Download option
                    img = dot.pipe(format='png')
                    st.download_button(
                        label="Download Flowchart as PNG",
                        data=img,
                        file_name=f"{role_choice}_roadmap.png",
                        mime="image/png",
                        key="download_roadmap"
                    )

                    # Interactive textual display
                    for lvl, weeks in data.items():
                        with st.expander(f"### {lvl} Details", expanded=False):
                            for week, tasks in weeks.items():
                                with st.expander(f"**{week} Tasks**", expanded=False):
                                    for t in tasks:
                                        st.checkbox(t, key=f"{lvl}_{week}_{t}", disabled=True)
                            st.markdown("---")
                else:
                    st.error(res.json().get("error", "No roadmap found."))
            except Exception as e:
                st.error(f"Failed to fetch roadmap: {e}")

# ============== RESUME ANALYZER TAB ==============
with tab_resume:
    st.caption("Upload your resume (PDF/DOCX). Optionally pick a target role to compute ATS keyword score. AI analysis powered by OpenAI (requires OPENAI_API_KEY env var).")
    target_role = st.selectbox("Target role", ["", "SDE", "Data Scientist", "Data Engineer", "Business Analyst", "QA Engineer"], key="target_role")
    upload = st.file_uploader("Choose file", type=["pdf", "docx"], accept_multiple_files=False, key="resume_upload")

    if st.button("Analyze Resume", key="analyze_resume_button") and upload:
        with st.spinner("Analyzing resume with AI..."):
            try:
                files = {"resume": (upload.name, upload.getvalue(), upload.type)}
                data = {}
                if target_role:
                    data["target_role"] = target_role
                res = requests.post(f"{BACKEND}/upload_resume", files=files, data=data, timeout=90)
                if res.status_code == 200:
                    payload = res.json()
                    st.success(f"Processed **{payload['file']}**")

                    ats = payload.get("ats", {})
                    with st.expander("ATS Score Details", expanded=True):
                        st.metric("Score", f"{ats.get('score', 0)} / 100")
                        st.write("Matched keywords:", ", ".join(ats.get("hits", [])) or "—")
                        if ats.get("missing"):
                            st.write("Missing keywords (consider adding):", ", ".join(ats["missing"]))

                    sugg = payload.get("suggestions", [])
                    if sugg:
                        with st.expander("Suggestions", expanded=False):
                            for s in sugg:
                                st.markdown(f"- {s}")

                    llm = payload.get("llm_feedback") or []
                    if llm:
                        with st.expander("AI Feedback (Powered by OpenAI)", expanded=False):
                            for b in llm:
                                st.markdown(f"- {b}")
                    else:
                        st.info("Tip: Set the environment variable `OPENAI_API_KEY` to enable AI feedback.")
                else:
                    st.error(res.json().get("error", "Resume analysis failed."))
            except Exception as e:
                st.error(f"Failed to analyze: {e}")

st.markdown("---")
st.caption("© Intelectra")