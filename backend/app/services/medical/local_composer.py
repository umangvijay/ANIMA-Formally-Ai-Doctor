"""Structured local composer — rich, schema-complete answers on Tier 3.

Parses the retrieved seed knowledge (which follows "## Condition / - Self-care:
/ - Routine visit: / - Urgent: / Red flags: / What helps: / See a doctor:"
conventions) into exactly the structured schema the UI needs:

  likely_causes        — condition headings AND sub-conditions from bullet
                         labels ("Migraine: one-sided throbbing, nausea…"),
                         each with a *quoted* matching passage as its `why`,
                         medical names, and an overlap-based likelihood
  symptoms_to_watch    — routine-review sentences from matched conditions
  home_remedies        — Self-care/What-helps clauses with botanical names
  preventions          — prevention/risk sections + "avoid X" clauses
  precautions          — caution clauses ("not more than…", "avoid…")
  cure_path            — recovery/treatment sentences from matched conditions
  when_to_see_doctor   — Urgent:/Red flags:/See a doctor:/Routine visit lines
  questions_for_doctor — generic trio + one derived from the top match

Everything is derived from the retrieved chunks for THIS query — nothing is a
fixed answer. Unknown medical names stay empty rather than invented.
"""
from __future__ import annotations

import re

# Stopwords mirrored from the retriever so "with"/"light"-style coincidences
# don't manufacture false condition matches.
_STOP = set(
    "the a an of and or to in for with on is are was were be been by at as from that this it its "
    "into if then than so such not no nor but about over under after before between during without "
    "within also may can could should would might will shall must do does did done has have had my "
    "me i you your very some feel feels feeling get getting got when what which while who how why".split()
)

# Well-established medical names for common everyday conditions. Only used
# when the retrieved condition heading clearly matches — never guessed.
# (clinical name, everyday common name)
_MEDICAL_NAMES = {
    "sore throat": ("Pharyngitis / Tonsillitis", "strep or raw throat"),
    "throat": ("Pharyngitis", "throat infection"),
    "cough": ("Tussis (persistent cough)", "persistent cough"),
    "fever": ("Pyrexia", "high temperature"),
    "headache": ("Cephalalgia", "head pain"),
    "migraine": ("Migraine without aura", "sick headache"),
    "tension-type": ("Tension-type headache", "stress headache"),
    "dizziness": ("Vertigo / presyncope", "light-headedness"),
    "tiredness": ("Fatigue", "exhaustion / low energy"),
    "fatigue": ("Fatigue", "exhaustion / low energy"),
    "heartburn": ("Gastroesophageal reflux (GERD)", "acid reflux"),
    "acid reflux": ("Gastroesophageal reflux disease (GERD)", "acid reflux"),
    "reflux": ("Gastroesophageal reflux disease (GERD)", "acid reflux"),
    "gerd": ("Gastroesophageal reflux disease (GERD)", "acid reflux"),
    "indigestion": ("Functional dyspepsia", "indigestion"),
    "knee": ("Knee pain (patellofemoral / overuse)", "knee pain"),
    "shoulder": ("Shoulder overuse injury", "shoulder strain"),
    "sprain": ("Ligament sprain", "twisted joint"),
    "strain": ("Muscle strain", "pulled muscle"),
    "lumbago": ("Non-specific low back pain (lumbago)", "back strain"),
    "sprain": ("Ligament sprain (RICE first aid)", "twisted joint"),
    "ankle": ("Ankle sprain", "twisted ankle"),
    "swollen joint": ("Joint sprain / effusion after injury", "swollen joint"),
    "bloating": ("Abdominal distension / functional dyspepsia", "gas / swollen stomach"),
    "back pain": ("Lumbago (non-specific low back pain)", "lower back strain"),
    "sleep": ("Insomnia", "trouble sleeping"),
    "urination": ("Polyuria / dysuria", "burning or frequent peeing"),
    "thirst": ("Polydipsia", "always thirsty"),
    "joint": ("Arthralgia", "joint pain"),
    "mole": ("Melanocytic nevus (changes warrant review)", "changing mole"),
    "anemia": ("Iron-deficiency anemia", "low blood iron"),
    "rash": ("Dermatitis / urticaria", "skin rash / hives"),
    "abdominal pain": ("Abdominal pain (non-specific)", "stomach ache"),
    "vomiting": ("Emesis", "throwing up"),
    "diarrhea": ("Gastroenteritis", "loose motions / stomach flu"),
    "constipation": ("Obstipation / constipation", "blocked bowels"),
    "cold": ("Upper respiratory tract infection", "common cold"),
    "flu": ("Influenza-like illness", "the flu"),
    "influenza": ("Influenza", "the flu"),
    "covid": ("COVID-19 (SARS-CoV-2 infection)", "coronavirus infection"),
    "bronchitis": ("Acute bronchitis", "chest cold"),
    "pneumonia": ("Pneumonia (lung infection)", "chest infection"),
    "sinusitis": ("Acute rhinosinusitis", "sinus infection"),
    "hay fever": ("Allergic rhinitis", "hay fever / dust allergy"),
    "asthma": ("Bronchial asthma", "reactive airways"),
    "strep": ("Streptococcal pharyngitis", "strep throat"),
    "tonsillitis": ("Tonsillitis", "infected tonsils"),
    "ear": ("Otalgia", "earache"),
    "otitis": ("Otitis media / externa", "ear infection"),
    "gastroenteritis": ("Acute gastroenteritis", "stomach flu"),
    "food poisoning": ("Foodborne illness", "food poisoning"),
    "constipation": ("Obstipation / constipation", "blocked bowels"),
    "hemorrhoid": ("Hemorrhoids (piles)", "piles"),
    "urinary": ("Lower urinary tract infection (UTI)", "bladder infection"),
    "uti": ("Urinary tract infection", "bladder infection"),
    "kidney stones": ("Urolithiasis (renal calculi)", "kidney stones"),
    "dermatitis": ("Contact / atopic dermatitis", "skin allergy"),
    "urticaria": ("Urticaria", "hives"),
    "eczema": ("Atopic dermatitis", "eczema"),
    "ringworm": ("Tinea corporis", "ringworm / fungal infection"),
    "conjunctivitis": ("Conjunctivitis", "pink eye"),
    "dry eyes": ("Keratoconjunctivitis sicca", "dry eyes"),
    "anxiety": ("Generalized anxiety", "worry / panic"),
    "depression": ("Major depressive episode", "low mood"),
    "back pain": ("Non-specific low back pain (lumbago)", "back strain"),
    "wheeze": ("Reactive airway disease", "whistling breath"),
    "insomnia": ("Insomnia", "sleeplessness"),
    "fever": ("Pyrexia", "high temperature"),
}

# Accepted binomials for remedies that appear in the seed guidance.
_BOTANICAL = {
    "ginger": "Zingiber officinale",
    "chamomile": "Matricaria chamomilla",
    "peppermint": "Mentha × piperita",
    "turmeric": "Curcuma longa",
    "garlic": "Allium sativum",
    "honey": "Honey (Apis mellifera)",
    "lavender": "Lavandula angustifolia",
    "eucalyptus": "Eucalyptus globulus",
    "aloe": "Aloe vera",
    "fennel": "Foeniculum vulgare",
    "liquorice": "Glycyrrhiza glabra",
    "licorice": "Glycyrrhiza glabra",
    "fenugreek": "Trigonella foenum-graecum",
    "ashwagandha": "Withania somnifera",
    "green tea": "Camellia sinensis",
}

# Drug classes commonly involved per condition keyword — informational only,
# the guardrail strips any specific dosing and the UI frames it as
# "prescribed by a doctor, never self-start".
_RX_CLASSES = {
    "sore throat": "Antibiotics only if bacterial (strep) — a doctor decides after a test; analgesics for pain",
    "cough": "Antitussives or inhaled bronchodilators depending on cause — clinician-prescribed",
    "fever": "Antipyretics (e.g., paracetamol) per label; prescription antipyretics only in specific cases",
    "headache": "Analgesics; migraine-specific agents (triptans) are prescription-only",
    "migraine": "Migraine-specific agents (triptans) and preventive therapy are prescription-only; some over-the-counter analgesics help mild attacks",
    "heartburn": "Antacids over the counter; acid suppressants (PPIs) commonly prescribed short-term",
    "anemia": "Iron supplementation — dose and form must be prescribed after blood tests",
    "dizziness": "Treats the cause (hydration, blood-pressure review) — prescription depends on diagnosis",
    "sleep": "Short-term hypnotics are prescription-only; sleep hygiene comes first",
    "urination": "Antibiotics for confirmed UTI are prescription-only",
    "uti": "Antibiotics for confirmed UTI are prescription-only — a urine test guides the choice",
    "joint": "NSAIDs per label short-term; stronger agents are prescription-only",
    "asthma": "Reliever and controller inhalers are prescription-only — an action plan is essential",
    "eczema": "Flare creams (topical corticosteroids) are prescription-only; moisturizers are over the counter",
    "conjunctivitis": "Bacterial conjunctivitis may need prescription drops; most viral cases are self-limited",
    "anxiety": "CBT is first-line; anti-anxiety medicines are prescription-only",
    "diarrhea": "Oral rehydration over the counter; antibiotics only for confirmed bacterial causes, by prescription",
    "constipation": "Osmotic laxatives per label; stronger laxatives are prescription-only",
}

# Labeled lines that carry patient-facing guidance inside condition bodies
_LABEL_RE = re.compile(
    r"^(self-care|what helps(?:\s+[^:]{0,40})?|routine visit|urgent|red flags?|see a doctor|preventions?|avoid)\s*:\s*(.+)",
    re.I,
)

# "Label: description" sub-condition bullets, e.g. "Migraine: one-sided throbbing…"
# Labels may carry parenthetical clinical names, e.g. "Acid reflux (GERD): burning…"
_SUBCAUSE_RE = re.compile(r"^([A-Z][\w ()'/,×\-–—.]{2,60}?)\s*:\s*(.{30,})$")

_WATCH_WORDS = re.compile(
    r"\b(deserves?|warrants?|raises?|worsen\w*|no improvement|persists?|lasting|review|monitor)\b", re.I
)
_CURE_WORDS = re.compile(
    r"\b(resolve[sd]?|recover\w*|treat\w*|improve[sd]?|heal\w*|management|first step|plan)\b", re.I
)
_URGENT_HINT = re.compile(
    r"urgent|emergency|immediately|seek (care|help)|act fast|call |possible (stroke|meningitis|sepsis|"
    r"hemorrhage|heart attack|appendicitis)|thunderclap|911",
    re.I,
)


def _clean(text: str) -> str:
    text = re.sub(r"^[\s]*#+\s*", "", text)
    text = re.sub(r"\*\*", "", text)
    text = re.sub(r"^\s*[-•]\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _toks(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]{3,}", text.lower()) if t not in _STOP}


def _stem(t: str) -> str:
    """Light suffix stem so painful/pain, cramps/cramp, bloating/bloat align."""
    for suf in ("ingly", "edly", "ing", "ies", "ied", "ers", "er", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            base = t[: -len(suf)]
            if suf in ("ies", "ied"):
                base += "y"
            return base
    return t


def _match_count(query_toks: set[str], text_toks: set[str]) -> int:
    """Overlap with light stemming + substring containment (burn ⊂ heartburn,
    pain ⊂ painful) so real-world phrasings still match guidance headings."""
    n = 0
    text_stems = {_stem(t) for t in text_toks}
    for q in query_toks:
        qs = _stem(q)
        if q in text_toks or qs in text_stems:
            n += 1
            continue
        if len(qs) >= 4:
            for t in text_toks:
                if qs in t or (len(t) >= 4 and t in qs):
                    n += 1
                    break
    return n


def _overlap(text: str, qtoks: set[str]) -> int:
    return _match_count(qtoks, _toks(text))


def _reflow(text: str) -> list[str]:
    """Merge hard-wrapped markdown back into logical lines: a new logical line
    starts at a '- ' bullet, a heading, or a guidance label ("What helps…",
    "See a doctor…"); wrapped continuation lines join the previous one."""
    out: list[str] = []
    for para in re.split(r"\n{2,}", text):
        buf = ""
        for raw in para.splitlines():
            ln = raw.strip()
            if not ln:
                continue
            if re.match(r"-\s+", ln) or re.match(r"#{1,4}\s", ln):
                if buf:
                    out.append(buf)
                if re.match(r"#{1,4}\s", ln):
                    out.append(ln)  # a heading is always its own logical line
                    buf = ""
                else:
                    buf = re.sub(r"-\s+", "", ln, count=1).strip()
            elif re.match(
                r"^(what helps|self-care|see a doctor|red flag|urgent|routine visit|avoid|prevention)",
                ln, re.I,
            ) and buf:
                out.append(buf)
                buf = ln
            else:
                buf = f"{buf} {ln}".strip() if buf else ln
        if buf:
            out.append(buf)
    return out


def _plausible_condition(name: str) -> bool:
    """A condition name must look like a name — not a mid-sentence fragment
    from a chunk overlap cut ('; gentle movement resumes…')."""
    n = name.strip().rstrip(".,;")
    if not (3 <= len(n) <= 80):
        return False
    if n[0] in ";,.:\u2014\u2013-)('\"":
        return False
    if n[0].islower():
        return False
    if len(n.split()) > 10:
        return False
    return True

def _medical_for(name: str) -> tuple[str, str]:
    """(clinical name, common name) for a condition heading; ('', '') if unknown."""
    low = name.lower()
    best_key = ""
    for k in _MEDICAL_NAMES:
        if k in low and len(k) > len(best_key):
            best_key = k
    return _MEDICAL_NAMES.get(best_key, ("", ""))


def _split_clauses(text: str) -> list[str]:
    return [seg.strip(" .;") for seg in re.split(r"[,;]| — | - ", text) if len(seg.strip(" .;")) > 3]


def compose_structured(query: str, evidence_blocks: list[dict], focus: str,
                       urgency: str = "routine") -> dict:
    """Build the full chat schema from retrieved seed-style chunks."""
    qtoks = _toks(query)
    conditions: list[dict] = []
    remedies: list[dict] = []
    doctor_triggers: list[dict] = []
    watch: list[str] = []
    precautions: list[str] = []
    cure_bits: list[str] = []
    preventions: list[str] = []

    for block in evidence_blocks:
        text = block.get("text", "")
        if block.get("kind", "") == "dataset":
            continue  # exam chunks are not patient-structured
        # split the chunk into "## Heading" sections
        for sec in re.split(r"\n(?=#{1,3}\s)", text):
            lines = _reflow(sec)
            if not lines:
                continue
            head = _clean(lines[0]).lstrip("#").strip()
            head_l = head.lower()
            body = [_clean(l) for l in lines[1:]]
            if not head and not body:
                continue
            head_rel = _overlap(head, qtoks)
            body_rel = _overlap(" ".join(body)[:500], qtoks)
            is_guidance_heading = any(
                k in head_l for k in ("self-care", "routine", "urgent", "what helps", "see a doctor", "prevention")
            )

            # -------- labeled guidance lines anywhere in the section --------
            for b in ([head] if (":" in head and not body) else body):
                m = _LABEL_RE.match(b)
                if not m:
                    continue
                label, content = m.group(1).lower(), m.group(2).rstrip(" .")
                if label in ("self-care", "what helps"):
                    for r in _remedy_from_line(content):
                        r["detail"] = head if head else content[:80]
                        r["_section"] = head  # tie the remedy to its parent condition
                        remedies.append(r)
                    if label == "what helps":
                        cure_bits.append(content[:220])
                elif label == "urgent" or label.startswith("red flag"):
                    if len(content) > 20:
                        doctor_triggers.append({"trigger": content, "urgency": "urgent"})
                elif label in ("see a doctor", "routine visit"):
                    if len(content) > 20:
                        doctor_triggers.append(
                            {"trigger": content, "urgency": "soon" if label == "see a doctor" else "routine"}
                        )
                elif label.startswith("prevention"):
                    preventions.extend(p for p in _split_clauses(content) if len(p) > 25)
                elif label == "avoid":
                    if len(content) > 8:
                        precautions.append(content[0].lower() + content[1:])

            # -------- condition bullets: "Label: description" sub-causes --------
            section_conditions: list[dict] = []
            for b in body:
                if _LABEL_RE.match(b):
                    continue  # already handled as guidance
                bm = _SUBCAUSE_RE.match(b)
                if not bm:
                    continue
                label, desc = bm.group(1).strip(), bm.group(2).strip()
                if not _plausible_condition(label):
                    continue
                rel = _overlap(f"{label} {desc}", qtoks)
                if rel < 2:
                    continue
                med, common = _medical_for(label)
                section_conditions.append({
                    "name": label,
                    "medical_name": med,
                    "common_name": common,
                    "what_it_is": desc[:320],
                    "why": f"Your description matches this pattern: “{desc[:200]}”",
                    "likelihood": "common" if rel >= 4 else "possible",
                    "_rel": rel,
                    "_parent": head,
                })
                if _CURE_WORDS.search(desc):
                    cure_bits.append(desc[:220])

            # -------- whole-section condition (heading describes a condition) ----
            if (head_rel >= 1 and (body_rel >= 1 or head_rel >= 2 or is_guidance_heading)) and not section_conditions and _plausible_condition(head):
                plain_body = [b for b in body if not _LABEL_RE.match(b)] or body
                best = max(plain_body, key=lambda b: _overlap(b, qtoks)) if plain_body else head
                best_rel = _overlap(best, qtoks)
                why = (
                    f"Your description matches this passage from the indexed guidance: “{best[:200]}”"
                    if best_rel >= 1 else
                    f"Retrieved from the indexed guidance for “{focus}”"
                )
                med, common = _medical_for(head)
                section_conditions.append({
                    "name": head,
                    "medical_name": med,
                    "common_name": common,
                    "what_it_is": " ".join(body)[:320],
                    "why": why,
                    "likelihood": "common" if (head_rel >= 1 and best_rel >= 1) else "possible",
                    "_rel": max(head_rel, body_rel),
                    "_parent": "",
                })
            elif section_conditions and head_rel >= 2 and _plausible_condition(head):
                # the heading itself strongly matches — keep it as a grouping entry
                med, common = _medical_for(head)
                section_conditions.append({
                    "name": head,
                    "medical_name": med,
                    "common_name": common,
                    "what_it_is": " ".join(body)[:320],
                    "why": f"Indexed guidance groups these patterns under “{head}” for “{focus}”",
                    "likelihood": "possible",
                    "_rel": head_rel,
                    "_parent": "",
                })

            # -------- red-flag / urgent bullets without an explicit label ----
            for b in body:
                if _LABEL_RE.match(b):
                    continue
                if len(b) > 25 and _URGENT_HINT.search(b) and _overlap(b, qtoks) >= 1:
                    doctor_triggers.append({"trigger": b, "urgency": "urgent"})

            # -------- watch + cure sentences from matched conditions --------
            if head_rel >= 1 or body_rel >= 2:
                for b in body:
                    if _LABEL_RE.match(b):
                        continue
                    if len(b) > 30 and _WATCH_WORDS.search(b) and _overlap(b, qtoks) >= 1:
                        watch.append(b[:220])
                    if len(b) > 30 and _CURE_WORDS.search(b) and _overlap(b, qtoks) >= 1:
                        cure_bits.append(b[:220])

            # -------- prevention-oriented sections --------
            if re.search(r"prevent|risk factor", head_l) and body:
                for b in body:
                    if len(b) > 25 and not _LABEL_RE.match(b):
                        preventions.append(b[:220])

            conditions.extend(section_conditions)

    # -------- dedupe + cap --------
    conditions.sort(key=lambda c: -c.get("_rel", 0))
    unique_conditions: list[dict] = []
    seen_names: set[str] = set()
    for c in conditions:
        key = c["name"].lower()
        if key in seen_names:
            continue
        # a specific sub-cause (Migraine) supersedes its weaker grouping heading
        if c["_parent"] and c.get("_rel", 0) < 2 and any(
            u.get("_parent") == c["_parent"] and u.get("_rel", 0) > c.get("_rel", 0) for u in conditions
        ):
            continue
        seen_names.add(key)
        unique_conditions.append(c)
    conditions = unique_conditions[:5]

    def _dedupe(items: list[str]) -> list[str]:
        return list(dict.fromkeys(items))

    seen_r: set[str] = set()
    unique_remedies: list[dict] = []
    for r in remedies:
        key = r["action"].lower()
        if key not in seen_r:
            seen_r.add(key)
            unique_remedies.append(r)
    # prefer remedies from sections that matched a selected condition; keep
    # others only as backfill so unrelated sections don't lead the list
    matched_heads = {c["name"].lower() for c in conditions} | {
        (c.get("_parent") or "").lower() for c in conditions if c.get("_parent")
    }
    on_topic: list[dict] = []
    off_topic: list[dict] = []
    for r in unique_remedies:
        section = (r.pop("_section", "") or "").lower()
        (on_topic if section in matched_heads else off_topic).append(r)
    # off-topic remedies (right advice, wrong condition) only backfill when the
    # matched sections contributed none — never mix a gargle into chest pain
    remedies = on_topic if on_topic else off_topic
    remedies = remedies[:6]
    seen_t: set[str] = set()
    doctor_triggers = [
        d for d in doctor_triggers
        if not (d["trigger"].lower()[:60] in seen_t or seen_t.add(d["trigger"].lower()[:60]))
    ][:6]
    watch = _dedupe(watch)[:6]
    cure_bits = _dedupe(cure_bits)[:4]
    precautions = [p for p in _dedupe(precautions) if len(p) > 25][:5]
    preventions = [p for p in _dedupe(preventions) if len(p) > 25][:5]

    # "prescription" info — drug classes per matched condition, safely framed
    rx_notes: list[str] = []
    for cond in conditions:
        for key, val in _RX_CLASSES.items():
            if key in cond["name"].lower():
                if not any(cond["name"].lower() in n.lower() for n in rx_notes):
                    rx_notes.append(f"{cond['name']}: {val}")
                break
    rx_notes = list(dict.fromkeys(rx_notes))[:3]

    # confidence scales modestly with match strength — Tier 3 stays honest (< cloud tiers)
    rel_sum = sum(c.get("_rel", 0) for c in conditions[:2])
    confidence = round(min(0.6, 0.4 + 0.05 * min(4, len(conditions) + rel_sum)), 2) if conditions else 0.35

    top = conditions[0]["name"] if conditions else ""
    summary = (
        (
            f"Based on the indexed medical guidance, what you describe ({focus}) most closely aligns "
            f"with **{top}**"
            + (f" and {len(conditions) - 1} other pattern(s) below" if len(conditions) > 1 else "")
            + ". Self-care steps and clear doctor-visit triggers follow."
        )
        if conditions else
        f"The indexed guidance does not contain a close pattern match for “{focus}”. "
        "The most useful specifics to add: where exactly it hurts, when it started, what makes it "
        "better or worse, and any other symptoms alongside it."
    )

    return {
        "summary": summary,
        "focus": focus,
        "likely_causes": conditions,
        "symptoms_to_watch": watch or _default_watch(conditions),
        "home_remedies": remedies,
        "preventions": preventions,
        "cure_path": cure_bits,
        "medications_discussed": rx_notes,
        "when_to_see_doctor": doctor_triggers or _default_triggers(conditions),
        "questions_for_doctor": (
            ([f"Could this be {top}, and what test would confirm or rule that out?"] if top else [])
            + [
                "Could my symptoms share one underlying cause?",
                "Which tests would confirm or rule that out?",
                "What should make me come back sooner than planned?",
            ]
        )[:4],
        "urgency": _escalate_from_triggers(doctor_triggers, urgency),
        "confidence": confidence,
        "cited": list(range(1, min(4, len(evidence_blocks) + 1))),
    }


def _default_watch(conditions: list[dict]) -> list[str]:
    out = []
    for c in conditions[:3]:
        out.append(f"Worsening of {c['name'].lower()} despite self-care for 48–72 hours")
    out.append("New fever, spreading pain, or breathlessness")
    return out


def _default_triggers(conditions: list[dict]) -> list[dict]:
    """Safety-net trigger when nothing specific was retrieved for this query."""
    if not conditions:
        return []
    return [{
        "trigger": "Symptoms that are severe, sudden, or steadily worsening — or any red-flag sign "
                   "listed in the guidance above — need in-person assessment",
        "urgency": "soon",
    }]


def _remedy_from_line(line: str, context: str = "") -> list[dict]:
    line = re.sub(r"^(self-care|what helps)\s*:\s*", "", line.strip(), flags=re.I).strip(" -•")
    if len(line) < 8:
        return []
    # "fluids, salt-water gargle, lozenges" → three distinct remedies
    parts = [seg.strip(" .;") for seg in re.split(r",|;", line) if len(seg.strip(" .;")) > 3]
    if not parts:
        parts = [line]
    out = []
    for seg in parts[:4]:
        action = seg[:60].strip()
        if not action:
            continue
        # skip duration/prognosis clauses — they're facts, not actions
        if re.search(r"\b(resolve[sd]?|last[s]?|typically|usually lasts|weeks? to)\b", action, re.I) and not re.search(
            r"\b(fluid|water|rest|tea|gargle|lozenge|honey|heat|ice|sleep|bath|compress|eat|drink|avoid|apply|elevate|hydrate)\b", action, re.I
        ):
            continue
        botanical = ""
        for k, v in _BOTANICAL.items():
            if re.search(rf"\b{k}\b", seg.lower()):
                botanical = v
                break
        out.append({"action": action, "detail": context, "botanical_name": botanical, "caution": ""})
    return out


def _escalate_from_triggers(triggers: list[dict], base: str) -> str:
    """Generic red-flag triggers push to 'soon' (see a doctor); they can't know
    the user's actual severity, so the composer never jumps straight to urgent."""
    levels = {"self_care": 0, "routine": 1, "soon": 2, "urgent": 3, "emergency": 4}
    rank = levels.get(base, 1)
    for t in triggers:
        if t["urgency"] in ("urgent", "soon"):
            rank = max(rank, 2)
    return {v: k for k, v in levels.items()}[rank]


def preventions_clean(items: list[str]) -> list[str]:
    return [re.sub(r"^preventions?:\s*", "", i, flags=re.I) for i in items if len(i) > 25]
