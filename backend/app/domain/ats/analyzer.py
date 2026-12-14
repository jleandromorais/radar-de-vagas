"""Motor ATS: mede a compatibilidade entre um currículo e uma vaga.

Nota final (0-100) = soma ponderada de 5 componentes (cada um de 0 a 1):
  - skills      (40%): habilidades do dicionário pedidas na vaga e presentes no currículo
  - keywords    (20%): termos mais repetidos da vaga presentes no currículo
  - similarity  (20%): cosseno entre as frequências de termos (scikit-learn)
  - sections    (10%): currículo tem as seções que um ATS espera
  - format      (10%): contato, tamanho e resultados com números
Se a vaga não cita nenhuma habilidade do dicionário, o peso de skills vai para keywords.
"""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import date

from rapidfuzz import fuzz
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.domain.ats.catalog import SKILL_ALIASES, SKILL_CATEGORY, STOPWORDS

WEIGHTS = {"skills": 0.40, "keywords": 0.20, "similarity": 0.20, "sections": 0.10, "format": 0.10}
# Cosseno a partir do qual o texto é "muito parecido". Currículo x vaga raramente passa de 0,3:
# são documentos de tipos diferentes, mesmo quando o candidato é ideal.
SIMILARITY_CEILING = 0.30
TOKEN_PATTERN = r"(?u)\b[a-z][a-z0-9+#]{2,}\b"
STOPWORDS_LIST = sorted(STOPWORDS)
ALL_ALIASES = {alias for aliases in SKILL_ALIASES.values() for alias in aliases}

SECTIONS = {
    "Resumo profissional": (
        r"\b(resumo|perfil profissional|sobre mim|objetivo profissional|objetivo|summary|profile|about me)\b"
    ),
    "Experiência": r"\b(experiencia profissional|experiencias|historico profissional|experience|experiencia)\b",
    "Formação": r"\b(formacao academica|formacao|escolaridade|educacao|education|graduacao|bacharelado|tecnologo)\b",
    "Habilidades": r"\b(habilidades|competencias|skills|conhecimentos tecnicos|tecnologias|ferramentas)\b",
    "Idiomas": r"\b(idiomas|languages|ingles|english)\b",
}

PRIORITY_ORDER = {"alta": 0, "média": 1, "baixa": 2}

# Palavras que não servem como palavra-chave (verbos genéricos, níveis, nomes de cargo — o cargo é checado à parte)
KEYWORD_IGNORE = set(
    """
    criar tratar escrever garantir apoiar construir desenvolver realizar elaborar executar
    participar acompanhar auxiliar suporte manter gerar analisar identificar propor buscar utilizar
    usar avancado avancados avancada intermediario intermediaria basico basica fluente solidos
    analista desenvolvedor desenvolvedora engenheiro engenheira assistente especialista coordenador
    coordenadora gerente estagiario estagiaria tecnico tecnica auxiliar consultor consultora
    """.split()
)


# ---------- utilitários de texto ----------

def normalize(text: str) -> str:
    # Descrições de vaga trazem entidades HTML ("&nbsp;", "&amp;") que virariam palavras-chave falsas.
    text = re.sub(r"&?nbsp;?", " ", html.unescape(text), flags=re.IGNORECASE)
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9#+]", "", text)


def contains_term(norm_text: str, term: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
    return re.search(pattern, norm_text) is not None


def _count_term(norm_text: str, term: str) -> int:
    pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
    return len(re.findall(pattern, norm_text))


# ---------- extração ----------

def find_skills(
    norm_text: str,
    squashed: str | None = None,
    skill_aliases: dict[str, list[str]] | None = None,
) -> dict[str, int]:
    """Retorna {habilidade: nº de menções}. Usa o texto 'espremido' para pegar 'power-bi', 'node js'..."""
    aliases_map = skill_aliases if skill_aliases is not None else SKILL_ALIASES
    found: dict[str, int] = {}
    for skill, aliases in aliases_map.items():
        count = sum(_count_term(norm_text, a) for a in aliases)
        if not count and squashed is not None:
            count = sum(1 for a in aliases if len(_squash(a)) >= 5 and _squash(a) in squashed)
        if count:
            found[skill] = count
    return found


def extract_keywords(norm_job: str, top: int = 15, all_aliases: set[str] | None = None) -> list[str]:
    """Termos (1 e 2 palavras) mais frequentes da vaga, sem stopwords nem habilidades do dicionário."""
    try:
        vec = CountVectorizer(ngram_range=(1, 2), stop_words=STOPWORDS_LIST, token_pattern=TOKEN_PATTERN)
        counts = vec.fit_transform([norm_job]).toarray()[0]
    except ValueError:  # texto vazio
        return []
    terms = vec.get_feature_names_out()
    aliases_set = all_aliases if all_aliases is not None else ALL_ALIASES
    # palavras que são pedaço de uma habilidade citada na vaga ("power" de "power bi") já contam em skills
    skill_words = {w for a in aliases_set if " " in a and contains_term(norm_job, a) for w in a.split()}
    candidates = []
    for term, count in zip(terms, counts, strict=True):
        words = term.split()
        if term in aliases_set or any(w in aliases_set or w in skill_words or w in KEYWORD_IGNORE for w in words):
            continue
        if len(term) < 4 or term.isdigit():
            continue
        if len(words) == 2 and (count < 2 or term not in norm_job):  # bigrama real e repetido
            continue
        first = norm_job.find(term)
        candidates.append((-int(count), -len(term.split()), first if first >= 0 else 10**9, term))
    candidates.sort()
    picked: list[str] = []
    for _, _, _, term in candidates:
        if any(term in p or p in term for p in picked):
            continue
        picked.append(term)
        if len(picked) >= top:
            break
    return picked


def keyword_in_resume(term: str, norm_resume: str) -> bool:
    if contains_term(norm_resume, term):
        return True
    words = term.split()
    if len(words) == 1:
        # variação de plural/gênero: "integracao" x "integracoes", "analitico" x "analitica"
        stem = term[: max(5, len(term) - 3)]
        return re.search(r"(?<![a-z0-9])" + re.escape(stem), norm_resume) is not None
    return fuzz.partial_ratio(term, norm_resume) >= 90


def text_similarity(norm_job: str, norm_resume: str) -> float:
    # Sem IDF: com só dois documentos, o IDF dá peso MENOR justamente às palavras que os dois têm em comum.
    try:
        vec = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words=STOPWORDS_LIST,
            token_pattern=TOKEN_PATTERN,
            sublinear_tf=True,
            use_idf=False,
        )
        matrix = vec.fit_transform([norm_job, norm_resume])
    except ValueError:
        return 0.0
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def required_years(norm_job: str) -> int | None:
    patterns = [
        r"(\d{1,2})\s*\+?\s*(?:anos?|years?)\s+(?:de\s+)?(?:experiencia|experience|atuacao)",
        r"(?:experiencia|experience)\s+(?:minima\s+)?(?:de\s+)?(\d{1,2})\s*\+?\s*(?:anos?|years?)",
    ]
    values = [int(m) for p in patterns for m in re.findall(p, norm_job)]
    return max(values) if values else None


def estimated_resume_years(norm_resume: str) -> int | None:
    declared = re.findall(r"(\d{1,2})\s*\+?\s*anos?\s+de\s+experiencia", norm_resume)
    if declared:
        return max(int(v) for v in declared)
    this_year = date.today().year
    ranges = re.findall(
        r"((?:19|20)\d{2})\s*(?:-|–|a|ate)\s*(?:\d{1,2}/)?((?:19|20)\d{2}|atual|atualmente|presente|hoje|current|present)",
        norm_resume,
    )
    if not ranges:
        return None
    starts = [int(s) for s, _ in ranges]
    ends = [this_year if not e.isdigit() else int(e) for _, e in ranges]
    return max(0, max(ends) - min(starts))


def check_format(raw: str, norm_resume: str) -> dict:
    words = len(norm_resume.split())
    quantified = len(
        re.findall(
            r"\d+(?:[.,]\d+)?\s?%|r\$\s?\d|\b\d+\s?(?:x|mil|k)\b"
            r"|\b\d+\s+(?:de\s+)?(?:clientes|usuarios|relatorios|dashboards|projetos|pessoas|horas|processos"
            r"|minutos|dias|semanas|meses|analistas|testes|sistemas|equipes|membros|integracoes|apis|vagas)\b",
            norm_resume,
        )
    )
    return {
        "email": bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", raw)),
        "phone": bool(re.search(r"(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s.]?\d{4}", raw)),
        "linkedin": "linkedin.com/in" in norm_resume,
        "word_count": words,
        "quantified_results": quantified,
    }


def _format_score(fmt: dict) -> float:
    score = 0.2 * fmt["email"] + 0.2 * fmt["phone"] + 0.15 * fmt["linkedin"]
    wc = fmt["word_count"]
    score += 0.2 if 250 <= wc <= 1000 else (0.1 if 150 <= wc <= 1300 else 0)
    q = fmt["quantified_results"]
    score += 0.25 if q >= 3 else (0.12 if q >= 1 else 0)
    return score


def verdict(score: float) -> dict:
    if score >= 80:
        return {"level": "excelente", "label": "Excelente — pode enviar"}
    if score >= 65:
        return {"level": "bom", "label": "Bom — faça pequenos ajustes"}
    if score >= 50:
        return {"level": "medio", "label": "Médio — adapte antes de enviar"}
    return {"level": "baixo", "label": "Baixo — vaga pouco aderente"}


# ---------- análise principal ----------

def analyze(
    job_text: str,
    resume_text: str,
    job_title: str | None = None,
    *,
    skill_aliases: dict[str, list[str]] | None = None,
    skill_category: dict[str, str] | None = None,
) -> dict:
    aliases_map = skill_aliases if skill_aliases is not None else SKILL_ALIASES
    category_map = skill_category if skill_category is not None else SKILL_CATEGORY
    all_aliases = (
        ALL_ALIASES
        if skill_aliases is None
        else {alias for aliases in aliases_map.values() for alias in aliases}
    )

    norm_job = normalize(f"{job_title or ''} {job_text}")
    norm_resume = normalize(resume_text)
    squashed_resume = _squash(norm_resume)

    job_skills = find_skills(norm_job, skill_aliases=aliases_map)
    resume_skills = find_skills(norm_resume, squashed_resume, skill_aliases=aliases_map)
    matched_skills = sorted(job_skills, key=lambda s: -job_skills[s])
    missing_skills = [s for s in matched_skills if s not in resume_skills]
    matched_skills = [s for s in matched_skills if s in resume_skills]

    keywords = extract_keywords(norm_job, all_aliases=all_aliases)
    kw_matched = [k for k in keywords if keyword_in_resume(k, norm_resume)]
    kw_missing = [k for k in keywords if k not in kw_matched]

    cosine = text_similarity(norm_job, norm_resume)
    sections = {name: bool(re.search(p, norm_resume)) for name, p in SECTIONS.items()}
    fmt = check_format(resume_text, norm_resume)

    components = {
        "skills": len(matched_skills) / len(job_skills) if job_skills else None,
        "keywords": len(kw_matched) / len(keywords) if keywords else 0.0,
        "similarity": min(1.0, cosine / SIMILARITY_CEILING),
        "sections": sum(sections.values()) / len(sections),
        "format": _format_score(fmt),
    }
    weights = dict(WEIGHTS)
    if components["skills"] is None:
        weights["keywords"] += weights.pop("skills")
        components.pop("skills")
    score = round(100 * sum(components[k] * w for k, w in weights.items()), 1)

    experience = {"required_years": required_years(norm_job), "resume_years": estimated_resume_years(norm_resume)}
    title_in_resume = bool(job_title) and fuzz.partial_ratio(normalize(job_title), norm_resume) >= 85

    result = {
        "score": score,
        "verdict": verdict(score),
        "components": {k: round(v * 100, 1) for k, v in components.items()},
        "weights": {k: round(w * 100) for k, w in weights.items()},
        "skills": {
            "matched": [{"name": s, "category": category_map.get(s, "Outros")} for s in matched_skills],
            "missing": [{"name": s, "category": category_map.get(s, "Outros")} for s in missing_skills],
            "extra_in_resume": sorted(s for s in resume_skills if s not in job_skills),
        },
        "keywords": {"matched": kw_matched, "missing": kw_missing},
        "similarity_raw": round(cosine, 3),
        "sections": sections,
        "format": fmt,
        "experience": experience,
        "title_in_resume": title_in_resume,
    }
    result["suggestions"] = build_suggestions(result, job_title)
    return result


# ---------- sugestões do que editar ----------

ESSENTIAL_SECTIONS = ("Experiência", "Habilidades", "Formação")
CONTACT_FIELDS = (("e-mail", "email"), ("telefone", "phone"), ("LinkedIn", "linkedin"))


def _tip(section: str, priority: str, message: str) -> dict:
    return {"section": section, "priority": priority, "message": message}


def _skill_tips(r: dict) -> list[dict]:
    by_category: dict[str, list[str]] = {"tech": [], "Idiomas": [], "Comportamentais": []}
    for skill in r["skills"]["missing"]:
        key = skill["category"] if skill["category"] in by_category else "tech"
        by_category[key].append(skill["name"])

    tips = []
    if tech := by_category["tech"]:
        tips.append(_tip(
            "Habilidades", "alta",
            f"A vaga pede {', '.join(tech)} e isso não aparece no currículo. Se você tem, inclua em "
            "Habilidades e mostre onde usou na Experiência. Se não tem, é uma lacuna — não invente.",
        ))
    if languages := by_category["Idiomas"]:
        tips.append(_tip(
            "Idiomas", "alta",
            f"A vaga cita {', '.join(languages)}. Informe seu nível (básico, intermediário, avançado, fluente).",
        ))
    if soft := by_category["Comportamentais"]:
        tips.append(_tip(
            "Resumo profissional", "baixa",
            f"A vaga valoriza {', '.join(soft)}. Mostre isso com um exemplo concreto em Experiência, "
            "não só como palavra solta.",
        ))
    return tips


def _wording_tips(r: dict, job_title: str | None) -> list[dict]:
    tips = []
    if job_title and not r["title_in_resume"]:
        tips.append(_tip(
            "Resumo profissional", "alta",
            f'Coloque o nome do cargo da vaga ("{job_title}") no topo do currículo ou no resumo — '
            "muitos ATS e recrutadores filtram pelo cargo.",
        ))
    missing, matched = r["keywords"]["missing"], r["keywords"]["matched"]
    if missing and len(missing) >= max(3, len(matched)):
        tips.append(_tip(
            "Experiência", "média",
            f"Termos importantes da vaga que não aparecem: {', '.join(missing[:8])}. "
            "Use as mesmas palavras da vaga ao descrever suas atividades (quando forem verdadeiras).",
        ))
    if r["components"]["similarity"] < 50:
        tips.append(_tip(
            "Resumo profissional", "alta",
            "O texto do currículo está pouco parecido com a vaga. Reescreva o resumo (3–4 linhas) usando o "
            "vocabulário da vaga e destacando as experiências mais ligadas a ela.",
        ))
    return tips


def _section_tips(r: dict) -> list[dict]:
    return [
        _tip(
            section,
            "alta" if section in ESSENTIAL_SECTIONS else "média",
            f'Não encontrei a seção "{section}". Crie um título claro para ela — o ATS procura essas seções.',
        )
        for section, present in r["sections"].items()
        if not present
    ]


def _format_tips(fmt: dict) -> list[dict]:
    tips = []
    if fmt["quantified_results"] < 3:
        tips.append(_tip(
            "Experiência", "média",
            'Poucos resultados com números. Troque frases como "responsável por relatórios" por '
            '"criei 12 dashboards que reduziram em 30% o tempo de fechamento".',
        ))
    if missing := [label for label, key in CONTACT_FIELDS if not fmt[key]]:
        priority = "média" if "e-mail" in missing else "baixa"
        tips.append(_tip("Contato", priority, f"Faltando no cabeçalho: {', '.join(missing)}."))

    words = fmt["word_count"]
    if words > 1000:
        tips.append(_tip(
            "Geral", "baixa",
            f"Currículo longo ({words} palavras). Fique entre 1 e 2 páginas, cortando o que não tem a ver com a vaga.",
        ))
    elif words < 250:
        tips.append(_tip(
            "Experiência", "média",
            f"Currículo curto ({words} palavras). Detalhe atividades, ferramentas e resultados de cada experiência.",
        ))
    return tips


def _experience_tips(exp: dict) -> list[dict]:
    required, actual = exp["required_years"], exp["resume_years"]
    if not required or actual is None or actual >= required:
        return []
    return [_tip(
        "Experiência", "média",
        f"A vaga pede {required}+ anos e o currículo mostra cerca de {actual}. Inclua projetos, estágios "
        "ou freelas relevantes com datas para mostrar o tempo real de prática.",
    )]


def build_suggestions(r: dict, job_title: str | None) -> list[dict]:
    tips = [
        *_skill_tips(r),
        *_wording_tips(r, job_title),
        *_section_tips(r),
        *_format_tips(r["format"]),
        *_experience_tips(r["experience"]),
    ]
    return sorted(tips, key=lambda t: PRIORITY_ORDER[t["priority"]])


def rank_resumes(job_text: str, resumes: list[tuple[int, str, str]], job_title: str | None = None) -> list[dict]:
    """Analisa a vaga contra vários currículos [(id, nome, texto)] e devolve do melhor para o pior."""
    results = [
        {"resume_id": rid, "resume_name": name, **analyze(job_text, text, job_title)}
        for rid, name, text in resumes
    ]
    results.sort(key=lambda r: -r["score"])
    return results
