import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    
    # ── Color Palette ──
    c_dark_navy = RGBColor(6, 11, 25)
    c_white = RGBColor(255, 255, 255)
    c_orange = RGBColor(249, 115, 22)
    c_purple = RGBColor(139, 92, 246)
    c_gray_bg = RGBColor(248, 250, 252)
    c_text_dark = RGBColor(15, 23, 42)
    c_text_muted = RGBColor(71, 85, 105)
    c_light_blue = RGBColor(59, 130, 246)
    
    # Blank layout is layout index 6
    blank_layout = prs.slide_layouts[6]
    
    def apply_slide_template(slide, title_text):
        # Background color
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = c_gray_bg
        
        # Header: Black Bar
        header_rect = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.2)
        )
        header_rect.fill.solid()
        header_rect.fill.fore_color.rgb = c_dark_navy
        header_rect.line.fill.background()
        
        # Title text
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.2), Inches(12.333), Inches(0.8))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title_text
        p.font.name = 'Outfit'
        p.font.size = Pt(36)
        p.font.bold = True
        p.font.color.rgb = c_white
        
        # Bottom Border: Gradient representation
        orange_bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(7.3), Inches(13.333), Inches(0.1)
        )
        orange_bar.fill.solid()
        orange_bar.fill.fore_color.rgb = c_orange
        orange_bar.line.fill.background()
        
        purple_bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(7.4), Inches(13.333), Inches(0.1)
        )
        purple_bar.fill.solid()
        purple_bar.fill.fore_color.rgb = c_purple
        purple_bar.line.fill.background()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 1: Cover Slide
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide1 = prs.slides.add_slide(blank_layout)
    bg1 = slide1.background
    bg1.fill.solid()
    bg1.fill.fore_color.rgb = c_dark_navy
    
    # Large Space/Earth Graphic Representation (Dark Glow Shape)
    glow_circle = slide1.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(7.5), Inches(1.0), Inches(5.0), Inches(5.0)
    )
    glow_circle.fill.solid()
    glow_circle.fill.fore_color.rgb = RGBColor(17, 24, 39)
    glow_circle.line.color.rgb = c_light_blue
    glow_circle.line.width = Pt(3)
    
    # Title "BHARATIYA ANTARIKSH HACKATHON 2026"
    title_box = slide1.shapes.add_textbox(Inches(0.75), Inches(0.75), Inches(7.0), Inches(2.0))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "BHARATIYA\nANTARIKSH\nHACKATHON"
    p.font.name = 'Outfit'
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = c_white
    
    p2 = tf.add_paragraph()
    p2.text = "2026"
    p2.font.name = 'Outfit'
    p2.font.size = Pt(40)
    p2.font.bold = True
    p2.font.color.rgb = c_orange
    
    # Form fields on the left
    fields_box = slide1.shapes.add_textbox(Inches(0.75), Inches(3.2), Inches(6.0), Inches(3.5))
    tf_f = fields_box.text_frame
    tf_f.word_wrap = True
    
    def add_form_field(tf, label, value):
        p_lbl = tf.add_paragraph()
        p_lbl.text = label
        p_lbl.font.name = 'Outfit'
        p_lbl.font.size = Pt(18)
        p_lbl.font.bold = True
        p_lbl.font.color.rgb = c_orange
        p_lbl.space_before = Pt(14)
        
        p_val = tf.add_paragraph()
        p_val.text = value
        p_val.font.name = 'Inter'
        p_val.font.size = Pt(16)
        p_val.font.color.rgb = c_white
        p_val.space_after = Pt(8)
        
    add_form_field(tf_f, "Team Name :", "PRAGYA")
    add_form_field(tf_f, "Team Leader Name :", "Ronak Jain")
    add_form_field(tf_f, "Problem Statement :", "Predictive NOC Dashboard & Local AI troubleshooting in air-gapped environments.")

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 2: Team Members
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide2 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide2, "Team Members")
    
    members = [
        {"role": "Team Leader", "name": "Ronak Jain", "college": "Indian Institute of Technology (IIT)"},
        {"role": "Team Member-1", "name": "[Insert Name]", "college": "[Insert College]"},
        {"role": "Team Member-2", "name": "[Insert Name]", "college": "[Insert College]"},
        {"role": "Team Member-3", "name": "[Insert Name]", "college": "[Insert College]"}
    ]
    
    coords = [
        (Inches(1.0), Inches(2.0)),
        (Inches(7.0), Inches(2.0)),
        (Inches(1.0), Inches(4.5)),
        (Inches(7.0), Inches(4.5))
    ]
    
    for i, m in enumerate(members):
        x, y = coords[i]
        
        # Rounded box card
        card = slide2.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, x, y, Inches(5.333), Inches(2.0)
        )
        card.fill.solid()
        card.fill.fore_color.rgb = c_white
        card.line.color.rgb = c_light_blue if i == 0 else RGBColor(226, 232, 240)
        card.line.width = Pt(2) if i == 0 else Pt(1)
        
        # Details inside the card
        tb = slide2.shapes.add_textbox(x + Inches(0.2), y + Inches(0.2), Inches(4.933), Inches(1.6))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_role = tf.paragraphs[0]
        p_role.text = m["role"]
        p_role.font.name = 'Outfit'
        p_role.font.size = Pt(20)
        p_role.font.bold = True
        p_role.font.color.rgb = c_orange if i == 0 else c_light_blue
        
        p_name = tf.add_paragraph()
        p_name.text = f"Name: {m['name']}"
        p_name.font.name = 'Inter'
        p_name.font.size = Pt(16)
        p_name.font.color.rgb = c_text_dark
        p_name.space_before = Pt(8)
        
        p_coll = tf.add_paragraph()
        p_coll.text = f"College: {m['college']}"
        p_coll.font.name = 'Inter'
        p_coll.font.size = Pt(14)
        p_coll.font.color.rgb = c_text_muted
        p_coll.space_before = Pt(4)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 3: Opportunity & Solution
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide3 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide3, "Opportunity")
    
    columns_data = [
        {
            "title": "1. How Different from Existing Ideas?",
            "bullets": [
                "Proactive vs Reactive: Most NOC dashboards display errors after they happen. PRAGYA predicts telemetry degradation using local machine learning.",
                "Zero External Egress: Standard ML/AI tools depend on cloud pipelines. PRAGYA is built for strictly air-gapped environments with 100% local operation."
            ]
        },
        {
            "title": "2. How it Solves the Problem?",
            "bullets": [
                "End-to-End Ingestion: Standardizes network telemetry into local storage databases.",
                "Fast Local Prediction: ML inference handles incoming metrics and warns operations prior to critical failure.",
                "RAG Orchestration: Offline Large Language Model (Phi-3) queries localized databases of runbooks to construct mitigation procedures."
            ]
        },
        {
            "title": "3. USP of the Proposed Solution",
            "bullets": [
                "Total Privacy & Compliance: Meets military, defense, and space network requirements.",
                "Explainable Anomalies: Predicts failure AND explains what to do in plain English.",
                "Ultra-low latency: Local databases provide high-speed queries without network lag."
            ]
        }
    ]
    
    col_width = Inches(3.6)
    spacing = Inches(0.4)
    start_x = Inches(0.75)
    
    for i, col in enumerate(columns_data):
        x = start_x + i * (col_width + spacing)
        
        card = slide3.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.8), col_width, Inches(5.1)
        )
        card.fill.solid()
        card.fill.fore_color.rgb = c_white
        card.line.color.rgb = RGBColor(226, 232, 240)
        
        tb = slide3.shapes.add_textbox(x + Inches(0.15), Inches(1.95), col_width - Inches(0.3), Inches(4.8))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_title = tf.paragraphs[0]
        p_title.text = col["title"]
        p_title.font.name = 'Outfit'
        p_title.font.size = Pt(20)
        p_title.font.bold = True
        p_title.font.color.rgb = c_orange
        p_title.space_after = Pt(12)
        
        for b in col["bullets"]:
            p_b = tf.add_paragraph()
            p_b.text = f"• {b}"
            p_b.font.name = 'Inter'
            p_b.font.size = Pt(13)
            p_b.font.color.rgb = c_text_dark
            p_b.space_before = Pt(8)
            p_b.line_spacing = 1.15

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 4: Core Features
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide4 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide4, "List of Features Offered by the Solution")
    
    features_left = [
        ("Real-Time Telemetry Ingestion", "Standardizes ingestion of latency, packet loss, and CPU metrics."),
        ("ML Anomaly Prediction", "Predicts MPLS and SD-WAN link failure hours before service impact."),
        ("Offline Local RAG Pipeline", "Leverages vector search over historical network incidents and PDFs.")
    ]
    features_right = [
        ("Offline AI Troubleshooting", "Integrates local Phi-3 LLM to answer engineering queries offline."),
        ("Glassmorphic NOC Interface", "Highly interactive and modern React UI featuring spatial telemetry maps."),
        ("Fault Injection Testbed", "Integrated simulation suite for validating prediction models in real-time.")
    ]
    
    def render_features(feat_list, x_pos):
        for idx, (title, desc) in enumerate(feat_list):
            y_pos = Inches(1.8) + idx * Inches(1.7)
            
            box = slide4.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE, x_pos, y_pos, Inches(5.5), Inches(1.4)
            )
            box.fill.solid()
            box.fill.fore_color.rgb = c_white
            box.line.color.rgb = RGBColor(226, 232, 240)
            
            tb = slide4.shapes.add_textbox(x_pos + Inches(0.2), y_pos + Inches(0.15), Inches(5.1), Inches(1.1))
            tf = tb.text_frame
            tf.word_wrap = True
            
            p_t = tf.paragraphs[0]
            p_t.text = title
            p_t.font.name = 'Outfit'
            p_t.font.size = Pt(18)
            p_t.font.bold = True
            p_t.font.color.rgb = c_light_blue
            
            p_d = tf.add_paragraph()
            p_d.text = desc
            p_d.font.name = 'Inter'
            p_d.font.size = Pt(14)
            p_d.font.color.rgb = c_text_muted
            p_d.space_before = Pt(6)
            
    render_features(features_left, Inches(0.85))
    render_features(features_right, Inches(6.98))

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 5: Process Flow Diagram
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide5 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide5, "Process Flow Diagram")
    
    # Title/caption box
    desc_box = slide5.shapes.add_textbox(Inches(0.75), Inches(1.4), Inches(11.833), Inches(0.6))
    desc_box.text_frame.word_wrap = True
    desc_p = desc_box.text_frame.paragraphs[0]
    desc_p.text = "How data flows through the air-gapped system in real-time:"
    desc_p.font.name = 'Inter'
    desc_p.font.size = Pt(16)
    desc_p.font.color.rgb = c_text_muted
    
    flow_steps = [
        ("Simulate", "Containerlab & FRRouting generated metrics"),
        ("Collect", "Telegraf scrapes & Prometheus stores metrics"),
        ("Predict", "XGBoost Engine flags potential failures"),
        ("Store", "PostgreSQL records high-risk alerts"),
        ("Trigger", "FastAPI alerts & React Dashboard updates"),
        ("Assist", "Phi-3 Copilot queries ChromaDB runbooks")
    ]
    
    step_width = Inches(3.6)
    step_height = Inches(1.1)
    
    coords_flow = [
        (Inches(0.75), Inches(2.2)), (Inches(4.85), Inches(2.2)), (Inches(8.95), Inches(2.2)),
        (Inches(8.95), Inches(4.5)), (Inches(4.85), Inches(4.5)), (Inches(0.75), Inches(4.5))
    ]
    
    for idx, (title, desc) in enumerate(flow_steps):
        x, y = coords_flow[idx]
        
        # Shape
        shape = slide5.shapes.add_shape(
            MSO_SHAPE.CHEVRON, x, y, step_width, step_height
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = c_white
        shape.line.color.rgb = c_orange if idx in [2, 5] else c_light_blue
        shape.line.width = Pt(2)
        
        # Text
        tb = slide5.shapes.add_textbox(x + Inches(0.4), y + Inches(0.1), step_width - Inches(0.8), step_height - Inches(0.2))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_t = tf.paragraphs[0]
        p_t.text = f"{idx+1}. {title}"
        p_t.font.name = 'Outfit'
        p_t.font.size = Pt(18)
        p_t.font.bold = True
        p_t.font.color.rgb = c_text_dark
        
        p_d = tf.add_paragraph()
        p_d.text = desc
        p_d.font.name = 'Inter'
        p_d.font.size = Pt(12)
        p_d.font.color.rgb = c_text_muted
        p_d.space_before = Pt(4)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 6: UI Showcases & Wireframes
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide6 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide6, "Glassmorphic NOC Dashboard")
    
    # We will use actual images if they exist
    img_path1 = r"C:\Users\Ronak Jain\.gemini\antigravity-ide\brain\1368f9a3-2eba-4ed2-b108-cdd9f638523f\media__1782493814848.png"
    img_path2 = r"C:\Users\Ronak Jain\.gemini\antigravity-ide\brain\1368f9a3-2eba-4ed2-b108-cdd9f638523f\media__1782635828258.png"
    
    # Description block on the left
    desc_box = slide6.shapes.add_textbox(Inches(0.75), Inches(1.8), Inches(4.5), Inches(4.5))
    tf_desc = desc_box.text_frame
    tf_desc.word_wrap = True
    
    p_d1 = tf_desc.paragraphs[0]
    p_d1.text = "A Premium Operator Experience"
    p_d1.font.name = 'Outfit'
    p_d1.font.size = Pt(24)
    p_d1.font.bold = True
    p_d1.font.color.rgb = c_orange
    p_d1.space_after = Pt(12)
    
    features = [
        "Interactive Spatial Topology Map.",
        "Glassmorphism UI (translucent panes).",
        "Glowing Nodes to indicate network health.",
        "Real-time Telemetry Charts.",
        "Integrated Offline AI Copilot widget."
    ]
    
    for f in features:
        p = tf_desc.add_paragraph()
        p.text = f"• {f}"
        p.font.name = 'Inter'
        p.font.size = Pt(16)
        p.font.color.rgb = c_text_dark
        p.space_before = Pt(8)
    
    # Try to add Image 1
    if os.path.exists(img_path1):
        # Adding a border around the image
        img1_border = slide6.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(5.4), Inches(1.7), Inches(7.2), Inches(2.4)
        )
        img1_border.fill.solid()
        img1_border.fill.fore_color.rgb = c_dark_navy
        img1_border.line.color.rgb = c_light_blue
        img1_border.line.width = Pt(2)
        slide6.shapes.add_picture(img_path1, Inches(5.5), Inches(1.8), height=Inches(2.2))
    
    # Try to add Image 2
    if os.path.exists(img_path2):
        img2_border = slide6.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(5.4), Inches(4.4), Inches(7.2), Inches(2.4)
        )
        img2_border.fill.solid()
        img2_border.fill.fore_color.rgb = c_dark_navy
        img2_border.line.color.rgb = c_light_blue
        img2_border.line.width = Pt(2)
        slide6.shapes.add_picture(img_path2, Inches(5.5), Inches(4.5), height=Inches(2.2))

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 7: System Architecture Diagram
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide7 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide7, "System Architecture Diagram")
    
    arch_layers = [
        {"name": "Presentation Layer", "tech": "React Dashboard / Web UI", "color": c_orange},
        {"name": "Application & Orchestration Layer", "tech": "FastAPI Services / Python Middleware / Local RAG Engine", "color": c_light_blue},
        {"name": "Database & Models Layer", "tech": "PostgreSQL (Alerts) / Prometheus (Metrics) / ChromaDB (Vector store) / XGBoost Engine", "color": c_dark_navy},
        {"name": "Ingestion Layer", "tech": "Telegraf Daemon / Prometheus Pushgateway", "color": c_light_blue},
        {"name": "Network Source Layer", "tech": "Containerlab / FRRouting Nodes / BGP Daemon", "color": c_orange}
    ]
    
    for idx, layer in enumerate(arch_layers):
        y_pos = Inches(1.7) + idx * Inches(1.1)
        
        box = slide7.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0.75), y_pos, Inches(11.833), Inches(0.9)
        )
        box.fill.solid()
        box.fill.fore_color.rgb = layer["color"]
        box.line.color.rgb = c_white
        box.line.width = Pt(1.5)
        
        tb = slide7.shapes.add_textbox(Inches(0.95), y_pos + Inches(0.05), Inches(11.433), Inches(0.8))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_name = tf.paragraphs[0]
        p_name.text = layer["name"]
        p_name.font.name = 'Outfit'
        p_name.font.size = Pt(18)
        p_name.font.bold = True
        p_name.font.color.rgb = c_white if layer["color"] in [c_dark_navy, c_light_blue] else c_dark_navy
        
        p_tech = tf.add_paragraph()
        p_tech.text = layer["tech"]
        p_tech.font.name = 'Inter'
        p_tech.font.size = Pt(14)
        p_tech.font.color.rgb = c_gray_bg if layer["color"] in [c_dark_navy, c_light_blue] else c_text_dark
        p_tech.space_before = Pt(4)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 8: Technologies Used
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide8 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide8, "Technologies to be Used in the Solution")
    
    tech_data = [
        {
            "category": "Simulation & Ingestion",
            "techs": ["Containerlab (Network Lab)", "FRRouting (Ospf/Bgp routing)", "Telegraf (Telemetry agent)"]
        },
        {
            "category": "Storage & Databases",
            "techs": ["PostgreSQL (Alert Logs)", "Prometheus (Time-Series metrics)", "ChromaDB (Vector Database)"]
        },
        {
            "category": "Inference & Intelligence",
            "techs": ["Ollama (LLM runner)", "Phi-3 Mini (3.8B parameters)", "XGBoost (Prediction Model)"]
        },
        {
            "category": "Backend & API",
            "techs": ["FastAPI (Python API)", "Uvicorn (Asynchronous server)", "Docker Compose (Deployment)"]
        }
    ]
    
    col_width = Inches(2.7)
    spacing = Inches(0.3)
    start_x = Inches(0.75)
    
    for i, col in enumerate(tech_data):
        x = start_x + i * (col_width + spacing)
        
        card = slide8.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.8), col_width, Inches(5.1)
        )
        card.fill.solid()
        card.fill.fore_color.rgb = c_white
        card.line.color.rgb = c_light_blue if i in [0, 2] else c_orange
        card.line.width = Pt(2)
        
        tb = slide8.shapes.add_textbox(x + Inches(0.15), Inches(1.95), col_width - Inches(0.3), Inches(4.8))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_cat = tf.paragraphs[0]
        p_cat.text = col["category"]
        p_cat.font.name = 'Outfit'
        p_cat.font.size = Pt(18)
        p_cat.font.bold = True
        p_cat.font.color.rgb = c_text_dark
        p_cat.space_after = Pt(12)
        
        for t in col["techs"]:
            p_t = tf.add_paragraph()
            p_t.text = t
            p_t.font.name = 'Inter'
            p_t.font.size = Pt(14)
            p_t.font.bold = True
            p_t.font.color.rgb = c_light_blue
            p_t.space_before = Pt(12)
            
            p_td = tf.add_paragraph()
            p_td.text = "Provides reliable core infrastructure for offline processing."
            p_td.font.name = 'Inter'
            p_td.font.size = Pt(11)
            p_td.font.color.rgb = c_text_muted
            p_td.space_before = Pt(2)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 9: Estimated Implementation Cost
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide9 = prs.slides.add_slide(blank_layout)
    apply_slide_template(slide9, "Estimated Implementation Cost")
    
    cost_blocks = [
        {"title": "Open Source Software Stack", "price": "$0.00", "desc": "All system core services (Ollama, PostgreSQL, FastAPI, Prometheus, Docker Compose, XGBoost) use open license structures, requiring no external license payments."},
        {"title": "Offline Local Hardware", "price": "$1,200 - $2,500", "desc": "A standard on-prem server/workstation equipped with consumer/enterprise-grade GPUs (e.g. NVIDIA RTX 3060/4060) is required to run high-speed local inference for the Phi-3 LLM."},
        {"title": "Deployment Overhead", "price": "Negligible", "desc": "Single-command container deployment lowers pipeline complexity, requiring minimal administrative overhead and reducing deployment maintenance costs."}
    ]
    
    for idx, block in enumerate(cost_blocks):
        y_pos = Inches(1.8) + idx * Inches(1.7)
        
        box = slide9.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), y_pos, Inches(11.833), Inches(1.4)
        )
        box.fill.solid()
        box.fill.fore_color.rgb = c_white
        box.line.color.rgb = RGBColor(226, 232, 240)
        
        # Left text frame: Name & Price
        tb_left = slide9.shapes.add_textbox(Inches(0.95), y_pos + Inches(0.15), Inches(4.5), Inches(1.1))
        tf_l = tb_left.text_frame
        tf_l.word_wrap = True
        
        p_t = tf_l.paragraphs[0]
        p_t.text = block["title"]
        p_t.font.name = 'Outfit'
        p_t.font.size = Pt(20)
        p_t.font.bold = True
        p_t.font.color.rgb = c_light_blue
        
        p_p = tf_l.add_paragraph()
        p_p.text = f"Cost: {block['price']}"
        p_p.font.name = 'Outfit'
        p_p.font.size = Pt(18)
        p_p.font.bold = True
        p_p.font.color.rgb = c_orange
        p_p.space_before = Pt(4)
        
        # Right text frame: Description
        tb_right = slide9.shapes.add_textbox(Inches(5.75), y_pos + Inches(0.15), Inches(6.5), Inches(1.1))
        tf_r = tb_right.text_frame
        tf_r.word_wrap = True
        
        p_d = tf_r.paragraphs[0]
        p_d.text = block["desc"]
        p_d.font.name = 'Inter'
        p_d.font.size = Pt(14)
        p_d.font.color.rgb = c_text_dark
        p_d.line_spacing = 1.25

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SLIDE 10: Thank You
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    slide10 = prs.slides.add_slide(blank_layout)
    bg10 = slide10.background
    bg10.fill.solid()
    bg10.fill.fore_color.rgb = c_dark_navy
    
    # Big central circle background graphic representing Earth
    earth = slide10.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(3.666), Inches(0.75), Inches(6.0), Inches(6.0)
    )
    earth.fill.solid()
    earth.fill.fore_color.rgb = RGBColor(17, 24, 39)
    earth.line.color.rgb = c_light_blue
    earth.line.width = Pt(4)
    
    # Hackathon text in the center
    tb_thank = slide10.shapes.add_textbox(Inches(2.0), Inches(1.7), Inches(9.333), Inches(4.1))
    tf_th = tb_thank.text_frame
    tf_th.word_wrap = True
    
    p_hc = tf_th.paragraphs[0]
    p_hc.alignment = PP_ALIGN.CENTER
    p_hc.text = "BHARATIYA ANTARIKSH HACKATHON\n2026"
    p_hc.font.name = 'Outfit'
    p_hc.font.size = Pt(36)
    p_hc.font.bold = True
    p_hc.font.color.rgb = c_white
    
    p_ty = tf_th.add_paragraph()
    p_ty.alignment = PP_ALIGN.CENTER
    p_ty.text = "THANK YOU"
    p_ty.font.name = 'Outfit'
    p_ty.font.size = Pt(56)
    p_ty.font.bold = True
    p_ty.font.color.rgb = c_orange
    p_ty.space_before = Pt(32)
    
    # Save presentation
    filename = "PRAGYA_Hackathon_Presentation_V2.pptx"
    prs.save(filename)
    print(f"Presentation saved successfully as {filename}")

if __name__ == "__main__":
    create_presentation()
