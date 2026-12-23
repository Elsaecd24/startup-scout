"""Web demo. Run locally with:  uv run streamlit run app.py"""

from __future__ import annotations

import os

import streamlit as st

# On Streamlit Community Cloud, API keys are stored as "secrets": expose them as environment variables.
for _key in ("MISTRAL_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "GITHUB_TOKEN"):
    try:
        if _key in st.secrets and not os.getenv(_key):
            os.environ[_key] = st.secrets[_key]
    except Exception:  # noqa: BLE001 - no secrets file locally
        pass

from scout.config import DEFAULT_MODEL, MODELS, Budget  # noqa: E402
from scout.research import STEP_LABELS, research  # noqa: E402
from scout.schemas import PROFILE_FIELDS  # noqa: E402

FIELD_LABELS = {
    "one_liner": "En une phrase", "sector": "Secteur", "business_model": "Modèle", "product": "Produit",
    "target_customers": "Clients cibles", "founders": "Fondateurs", "founding_year": "Année de création",
    "headquarters": "Siège", "last_funding": "Dernière levée", "investors": "Investisseurs",
    "notable_customers": "Clients / partenaires", "team_size": "Taille de l'équipe",
    "deeptech_signals": "Signaux deeptech",
}
LEVEL_ICONS = {"ok": "✅", "info": "ℹ️", "warning": "⚠️", "alert": "🚨"}
STEPS_FR = {
    "web_researcher": "Lecture du site web", "entity_resolver": "Identification de l'entité dans le registre",
    "profile_extractor": "Extraction des faits sourcés", "single_agent": "Agent unique : site + registre",
    "verifier": "Vérification de chaque fait", "memo_writer": "Rédaction du mémo",
}
EXAMPLES = {"Pasqal": "https://www.pasqal.com", "Quandela": "https://www.quandela.com",
            "Alice & Bob": "https://alice-bob.com", "Dust": "https://dust.tt"}

st.set_page_config(page_title="Startup Scout", page_icon="🔎", layout="wide")
st.title("🔎 Startup Scout")
st.caption("Des agents IA lisent le site d'une startup française, identifient l'entité légale dans le registre "
           "officiel et rédigent une fiche investisseur où chaque fait est sourcé et vérifié.")

with st.sidebar:
    st.header("Réglages")
    names = list(MODELS)
    model = st.selectbox("Modèle", names, index=names.index(DEFAULT_MODEL) if DEFAULT_MODEL in names else 0,
                         help="'fake' fonctionne sans clé API (réponses simplistes, pour tester).")
    st.caption(MODELS[model].note)
    mode = st.radio("Stratégie", ["multi", "single"], format_func=lambda m: {
        "multi": "Multi-agents (spécialisés, en parallèle)", "single": "Agent unique (référence)"}[m])
    max_pages = st.slider("Pages du site à lire", 2, 12, Budget.max_pages)
    st.divider()
    st.caption("Exemples")
    for ex_name, ex_url in EXAMPLES.items():
        if st.button(ex_name, width="stretch"):
            st.session_state["name"], st.session_state["website"] = ex_name, ex_url

col1, col2 = st.columns([1, 2])
name = col1.text_input("Nom de la startup", key="name", placeholder="Pasqal")
website = col2.text_input("Site web", key="website", placeholder="https://www.pasqal.com")

if st.button("Lancer la recherche", type="primary", disabled=not (name and website)):
    with st.status("Recherche en cours…", expanded=True) as status:
        def on_step(node: str, output: dict) -> None:
            st.write(f"✓ {STEPS_FR.get(node, STEP_LABELS.get(node, node))}")
            for line in output.get("log", []):
                st.caption(line)

        result = research(name, website, model=model, mode=mode, budget=Budget(max_pages=max_pages),
                          on_step=on_step)
        status.update(label="Erreur" if result["error"] else "Recherche terminée",
                      state="error" if result["error"] else "complete", expanded=False)
    st.session_state["result"] = result

result = st.session_state.get("result")
if result:
    if result["error"]:
        st.error(f"La recherche a échoué : {result['error']}")
    stats, grounding, resolution = result["stats"], result["grounding"], result.get("resolution") or {}
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("SIREN", resolution.get("siren") or "—", resolution.get("confidence"))
    c2.metric("Faits vérifiés", f"{grounding.get('grounded', 0)}/{grounding.get('claims', 0)}")
    c3.metric("Appels au modèle", stats["api_calls"], f"{stats['cache_hits']} en cache", delta_color="off")
    c4.metric("Durée", f"{stats['seconds']} s")
    cost = stats.get("estimated_cost_usd")
    c5.metric("Coût estimé (tarif payant)", "—" if cost is None else f"${cost:.4f}")

    tabs = st.tabs(["Mémo", "Faits sourcés", "Registre", "Vérifications", "Journal"])
    with tabs[0]:
        st.markdown(result["memo"] or "_Pas de mémo._")
        st.download_button("Télécharger le mémo (.md)", result["memo"] or "", file_name=f"{result['name']}.md")
    with tabs[1]:
        rows = []
        for field in PROFILE_FIELDS:
            value = (result.get("annotated_profile") or {}).get(field)
            for claim in value if isinstance(value, list) else [value]:
                if claim:
                    rows.append({"Champ": FIELD_LABELS.get(field, field), "Valeur": claim["value"],
                                 "Vérifié": "✅" if claim.get("grounded") else "❌ retiré",
                                 "Source": claim["source_url"], "Preuve (copiée du site)": claim["evidence"]})
        if rows:
            st.dataframe(rows, width="stretch", hide_index=True,
                         column_config={"Source": st.column_config.LinkColumn("Source")})
            st.caption("❌ = la phrase citée par le modèle n'a pas été retrouvée sur le site : le fait est retiré du mémo.")
        else:
            st.info("Aucun fait extrait.")
    with tabs[2]:
        reg = result.get("registry")
        if reg:
            st.markdown(f"**{reg['name']}** — SIREN [{reg['siren']}]({reg['url']}) — "
                        f"{'active' if reg['active'] else '🚨 fermée'}")
            st.write(f"Créée le {reg['creation_date']} · {reg['legal_form']} · {reg['city']} · "
                     f"effectif {reg['headcount'] or '?'} · activité {reg['activity_code']}")
            st.write("Dirigeants : " + ", ".join(f"{o['name']} ({o['role']})" for o in reg["officers"]))
            if reg.get("finances"):
                st.dataframe(reg["finances"], hide_index=True)
            st.caption(f"Raisonnement de l'agent : {resolution.get('rationale', '')}")
        else:
            st.warning("Entité légale non identifiée.")
        if result.get("siren_candidates"):
            st.caption("Numéros trouvés sur le site : " + ", ".join(c["siren"] for c in result["siren_candidates"]))
    with tabs[3]:
        for check in result["checks"]:
            st.write(f"{LEVEL_ICONS.get(check['level'], '')} {check['message']}")
    with tabs[4]:
        st.code("\n".join(result["log"]), language=None)
        st.write("Pages lues :")
        for page in result["pages"]:
            st.write(f"- [{page['title'] or page['url']}]({page['url']})")
