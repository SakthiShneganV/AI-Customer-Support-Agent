CSS = """
<style>
:root { --brand:#4f46e5; --brand2:#7c3aed; }
.block-container { padding-top: 1.5rem; max-width: 1200px; }
section[data-testid="stSidebar"] { background: linear-gradient(180deg,#1e1b4b 0%,#312e81 100%); }
section[data-testid="stSidebar"] * { color: #e0e7ff !important; }
section[data-testid="stSidebar"] .stButton button { background: rgba(255,255,255,.12); border: 0; }
div[data-testid="stMetric"] { background: rgba(127,127,127,.08); border: 1px solid rgba(127,127,127,.2);
  border-radius: 14px; padding: 14px 18px; }
.hero { background: linear-gradient(120deg,var(--brand),var(--brand2)); color:#fff; padding: 22px 28px;
  border-radius: 16px; margin-bottom: 18px; }
.hero h2 { margin:0; color:#fff; } .hero p { margin:4px 0 0; opacity:.9; }
.badge { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.75rem; font-weight:600;
  background:rgba(127,127,127,.18); margin-right:6px; }
.badge.warn { background:#fde68a; color:#78350f; } .badge.ok { background:#bbf7d0; color:#14532d; }
.stChatMessage { border-radius: 14px; }
@media (max-width: 700px) { .block-container { padding: 1rem .6rem; } .hero { padding: 16px; } }
</style>
"""
