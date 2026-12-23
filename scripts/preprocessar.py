"""Pré-processamento do banco dados/fonte/Projeto_Celulares.xlsx.

Não altera o arquivo original. Lê as 915 linhas, deriva variáveis e grava
em dados/processados/:
  celulares_tratados.csv
  celulares_modelo.csv
  mapeamento_processadores.csv
  dicionario_variaveis.csv
"""

from __future__ import annotations

import csv
import math
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "dados" / "fonte" / "Projeto_Celulares.xlsx"
OUT_DIR = ROOT / "dados" / "processados"

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


# ---------------------------------------------------------------------------
# Leitura do xlsx (sem openpyxl; a planilha original não é regravada)
# ---------------------------------------------------------------------------

def _colrow(cell_ref: str) -> tuple[int, int]:
    col = "".join(c for c in cell_ref if c.isalpha())
    row = int("".join(c for c in cell_ref if c.isdigit()))
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n, row


def _cell_value(c: ET.Element) -> str | None:
    t = c.attrib.get("t")
    v = c.find("m:v", NS)
    is_el = c.find("m:is", NS)
    if t == "inlineStr" and is_el is not None:
        return "".join(
            (x.text or "")
            for x in is_el.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
        )
    if v is not None and v.text is not None:
        return v.text
    return None


def load_raw() -> list[dict]:
    with zipfile.ZipFile(SRC) as z:
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows: dict[int, dict[int, str]] = defaultdict(dict)
    max_col = max_row = 0
    for c in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
        ref = c.attrib.get("r")
        if not ref:
            continue
        coln, rown = _colrow(ref)
        val = _cell_value(c)
        if val is not None:
            rows[rown][coln] = val
            max_col = max(max_col, coln)
            max_row = max(max_row, rown)
    headers = [rows[1].get(c, f"COL{c}") for c in range(1, max_col + 1)]
    data = []
    for r in range(2, max_row + 1):
        rec = {headers[i]: rows[r].get(i + 1) for i in range(len(headers))}
        rec["_row"] = r
        data.append(rec)
    return data


# ---------------------------------------------------------------------------
# Parses numéricos
# ---------------------------------------------------------------------------

def parse_price(s: str) -> float:
    return float(s.replace("USD", "").replace(",", "").strip())


def parse_weight(s: str) -> float:
    return float(s.replace("g", "").strip())


def parse_battery(s: str) -> float:
    return float(s.replace("mAh", "").replace(",", "").strip())


def parse_screen(s: str) -> float:
    m = re.search(r"[\d.]+", s)
    if not m:
        raise ValueError(f"tela sem número: {s!r}")
    return float(m.group())


def parse_ram(s: str) -> tuple[float | None, int]:
    """Retorna (ram_gb, ram_dual). Dual (8GB / 12GB) → (None, 1)."""
    if "/" in s:
        return None, 1
    m = re.search(r"([\d.]+)\s*GB", s, re.IGNORECASE)
    if not m:
        raise ValueError(f"RAM não parseada: {s!r}")
    return float(m.group(1)), 0


def parse_storage(model_name: str) -> float | None:
    m = re.search(r"(\d+)\s*(GB|TB)\s*$", model_name.strip(), re.IGNORECASE)
    if not m:
        return None
    n = float(m.group(1))
    if m.group(2).upper() == "TB":
        n *= 1024
    return n


def model_base(model_name: str) -> str:
    return re.sub(r"\s+\d+\s*(GB|TB)\s*$", "", model_name.strip(), flags=re.IGNORECASE)


# ---------------------------------------------------------------------------
# Câmeras
# ---------------------------------------------------------------------------

MP_TOKEN = re.compile(r"(\d+(?:\.\d+)?)\s*MP", re.IGNORECASE)


def mp_tokens(spec: str) -> list[float]:
    """Só tokens seguidos de MP. Não lê o 4 de '4K'."""
    return [float(x) for x in MP_TOKEN.findall(spec)]


def parse_front_camera(spec: str) -> tuple[float, int, int]:
    toks = mp_tokens(spec)
    if not toks:
        raise ValueError(f"front camera sem MP: {spec!r}")
    n = len(toks)
    if re.search(r"\bdual\b", spec, re.IGNORECASE) and n == 1:
        n = 2
    front_mp = max(toks)
    front_4k = 1 if re.search(r"4K", spec, re.IGNORECASE) else 0
    return front_mp, n, front_4k


def parse_back_camera(spec: str) -> tuple[float, int, int, int, int]:
    toks = mp_tokens(spec)
    if not toks:
        raise ValueError(f"back camera sem MP: {spec!r}")
    back_mp_main = max(toks)
    back_n_raw = len(toks)
    back_n = sum(1 for x in toks if x > 2)
    has_tele = 1 if re.search(r"telephoto|periscope", spec, re.IGNORECASE) else 0
    has_uw = 1 if re.search(r"ultra[-\s]?wide|ultrawide", spec, re.IGNORECASE) else 0
    return back_mp_main, back_n, back_n_raw, has_tele, has_uw


# ---------------------------------------------------------------------------
# Form factor
# ---------------------------------------------------------------------------

FOLD_RE = re.compile(
    r"""
    Z\s*Fold | Z\s*Flip |
    Fold\d | Fold\s | Flip\d |
    \bRazr\b |
    \bPocket\b |
    Find\s*N |
    Phantom\s*V\s*(Fold|Flip) |
    \bZero\s*Flip\b |
    Pro\s*Fold |
    Magic\s*Vs?\b | Magic\s*V\d |
    Mate\s*X(s)?(\s*\d|\d) | Mate\s*XT |
    OnePlus\s*Open |
    Galaxy\s*W2[12]\b |
    unfold
    """,
    re.IGNORECASE | re.VERBOSE,
)

TABLET_NAME_RE = re.compile(
    r"iPad|\bPad\b|Pad\d|Tablet|\bTab\b|Xpad|Megapad|MagicPad|MatePad",
    re.IGNORECASE,
)


def is_fold(model_name: str, screen: str) -> bool:
    return bool(FOLD_RE.search(model_name) or FOLD_RE.search(screen))


def is_tablet(model_name: str, screen_in: float, fold: bool) -> bool:
    if fold:
        return False
    if TABLET_NAME_RE.search(model_name):
        return True
    return screen_in >= 8.0


def form_factor(fold: bool, tablet: bool) -> str:
    if fold:
        return "foldable"
    if tablet:
        return "tablet"
    return "phone"


# ---------------------------------------------------------------------------
# Processador: família + faixa (BOM / posicionamento de mercado)
# ---------------------------------------------------------------------------

def processor_family(p: str) -> str:
    pl = p.lower()
    if "bionic" in pl or re.search(r"\bA1[1-9](\s|Pro|$)", p):
        return "Bionic"
    if "tensor" in pl:
        return "Tensor"
    if "exynos" in pl:
        return "Exynos"
    if "kirin" in pl:
        return "Kirin"
    if "dimensity" in pl:
        return "Dimensity"
    if (
        "helio" in pl
        or re.search(r"mediatek\s+g\d", pl)
        or re.search(r"mediatek\s+mt", pl)
    ):
        return "Helio"
    if "snapdragon" in pl or "msm" in pl:
        return "Snapdragon"
    if "unisoc" in pl or "spreadtrum" in pl:
        return "Unisoc"
    return "Outro"


def _snapdragon_tier(pl: str) -> str:
    # 8-series e 8xx históricos (835 a 888): flagship. Sem \b depois do número
    # porque o token costuma ser 778g / 888+ / 8gen.
    if re.search(r"\b8\s*elite|\b8\s*\+|\b8\s*gen|\b8s\s*gen", pl):
        return "flagship"
    m = re.search(r"\b(8\d{2})", pl)
    if m and int(m.group(1)) >= 835:
        return "flagship"
    if re.search(r"\b7(\s*gen|\s*\+|\s*plus|s\s*gen|\d{2})", pl):
        return "intermediario_alto"
    if re.search(r"\b6(\s*gen|s\b|\d{2})", pl):
        return "intermediario"
    if re.search(r"\b4(\s*gen|\d{2})", pl) or "msm" in pl:
        return "entrada"
    return "nao_classificado"


def _dimensity_tier(pl: str) -> str:
    m = re.search(r"dimensity\s*(\d+)", pl)
    if not m:
        return "nao_classificado"
    d = int(m.group(1))
    if d == 1080:
        return "intermediario"
    if d >= 9000:
        return "flagship"
    if d >= 8000 or 1000 <= d <= 1999:
        return "intermediario_alto"
    if d >= 6000 or 700 <= d <= 999:
        return "intermediario"
    return "nao_classificado"


def _exynos_tier(pl: str) -> str:
    m = re.search(r"exynos\s*(\d+)", pl)
    if not m:
        return "nao_classificado"
    n = int(m.group(1))
    if n in {2400, 2200, 2100, 990, 9825, 9810}:
        return "flagship"
    if n in {1380, 1280}:
        return "intermediario"
    if n in {850, 9609, 7870, 7570}:
        return "entrada"
    return "nao_classificado"


def _kirin_tier(pl: str) -> str:
    m = re.search(r"kirin\s*(\d+)", pl)
    if not m:
        return "nao_classificado"
    n = int(m.group(1))
    if n in {9000, 9010, 990}:
        return "flagship"
    if n in {985, 820}:
        return "intermediario_alto"
    if n in {710}:
        return "entrada"
    return "nao_classificado"


def processor_tier(p: str, family: str) -> str:
    pl = p.lower()
    if family in {"Bionic", "Tensor"}:
        return "flagship"
    if family in {"Helio", "Unisoc"}:
        return "entrada"
    if family == "Snapdragon":
        return _snapdragon_tier(pl)
    if family == "Dimensity":
        return _dimensity_tier(pl)
    if family == "Exynos":
        return _exynos_tier(pl)
    if family == "Kirin":
        return _kirin_tier(pl)
    return "nao_classificado"


def normalize_processor_label(p: str) -> str:
    s = re.sub(r"^Qualcomm\s+", "", p.strip())
    s = re.sub(r"^MediaTek\s+", "", s)
    return s


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def transform(raw: list[dict]) -> list[dict]:
    out = []
    for d in raw:
        price = parse_price(d["Launched Price (USA)"])
        ram_gb, ram_dual = parse_ram(d["RAM"])
        storage = parse_storage(d["Model Name"])
        screen = parse_screen(d["Screen Size"])
        fold = 1 if is_fold(d["Model Name"], d["Screen Size"]) else 0
        tablet = 1 if is_tablet(d["Model Name"], screen, bool(fold)) else 0
        fam = processor_family(d["Processor"])
        tier = processor_tier(d["Processor"], fam)
        front_mp, front_n, front_4k = parse_front_camera(d["Front Camera"])
        back_mp, back_n, back_n_raw, has_tele, has_uw = parse_back_camera(d["Back Camera"])
        year = int(d["Launched Year"])
        company = d["Company Name"]
        rec = {
            "row_id": d["_row"],
            "company_name": company,
            "company_group": "Vivo" if company == "iQOO" else company,
            "model_name": d["Model Name"],
            "model_base": model_base(d["Model Name"]),
            "price_usd": price,
            "log_price": math.log(price),
            "year": year,
            "year_c": year - 2024,
            "weight_g": parse_weight(d["Mobile Weight"]),
            "battery_mah": parse_battery(d["Battery Capacity"]),
            "screen_in": screen,
            "ram_gb": ram_gb,
            "ram_dual": ram_dual,
            "ram_orig": d["RAM"],
            "storage_gb": storage,
            "storage_missing": 1 if storage is None else 0,
            "processor_orig": d["Processor"],
            "processor_norm": normalize_processor_label(d["Processor"]),
            "processor_family": fam,
            "processor_tier": tier,
            "front_camera_orig": d["Front Camera"],
            "front_mp": front_mp,
            "front_n": front_n,
            "front_4k": front_4k,
            "back_camera_orig": d["Back Camera"],
            "back_mp_main": back_mp,
            "back_n": back_n,
            "back_n_raw": back_n_raw,
            "back_has_telephoto": has_tele,
            "back_has_ultrawide": has_uw,
            "is_fold": fold,
            "is_tablet": tablet,
            "form_factor": form_factor(bool(fold), bool(tablet)),
            "weight_orig": d["Mobile Weight"],
            "battery_orig": d["Battery Capacity"],
            "screen_orig": d["Screen Size"],
            "price_orig": d["Launched Price (USA)"],
            "year_orig": d["Launched Year"],
        }
        out.append(rec)
    return out


# Recorte do modelo principal (após diagnóstico): log(preço) ~ marca + faixa
# do chip + RAM + storage + missing + MP frontal + fold.
# Fora: processor_family (Apple ≡ Bionic), is_tablet, year_c, back_*, front_n.
# company_name e model_base só entram no cluster do erro padrão.
MODEL_COLS = [
    "price_usd",
    "log_price",
    "company_group",
    "processor_tier",
    "ram_gb",
    "log_ram",
    "ram_dual",
    "storage_gb",
    "storage_missing",
    "front_mp",
    "log_front_mp",
    "is_fold",
    "model_base",
    "company_name",
]


DICTIONARY = [
    ("row_id", "id", "Número da linha na planilha original (2 = primeira observação). Rastreio; não entra no modelo."),
    ("company_name", "categórica", "Marca original (18 níveis). Dummy no modelo, salvo se usar company_group."),
    ("company_group", "categórica", "Marca com iQOO agregado a Vivo (n=3). Fator principal de marca."),
    ("model_name", "identificador", "Nome comercial. Não é regressora. Só origem do storage e do model_base."),
    ("model_base", "agrupamento", "Nome sem o sufixo de storage. Cluster de SKU / erro padrão robusto."),
    ("price_usd", "resposta", "Preço de lançamento em dólares, da coluna dos EUA na base. Parse de USD / vírgula / casas decimais."),
    ("log_price", "resposta (transf.)", "Logaritmo natural de price_usd. Escala do modelo principal."),
    ("year", "numérica", "Ano de lançamento, 2014 a 2025."),
    ("year_c", "numérica", "year − 2024. Tendência; intercepto = 2024."),
    ("weight_g", "numérica", "Peso em gramas. Não usar junto com screen_in + battery + is_tablet (colinearidade)."),
    ("battery_mah", "numérica", "Capacidade em mAh. Mesma ressalva de form factor."),
    ("screen_in", "numérica", "Primeiro número da tela, em polegadas (tela principal / unfolded)."),
    ("ram_gb", "numérica", "RAM em GB. No arquivo tratado: NA nas 2 linhas 8GB/12GB. No arquivo do modelo: 10 (ponto médio) + ram_dual."),
    ("ram_dual", "dummy", "1 se RAM veio como faixa (8GB / 12GB)."),
    ("storage_gb", "numérica", "Armazenamento extraído do final do nome (TB×1024). NA se ausente."),
    ("storage_missing", "dummy", "1 se o nome não traz GB/TB. Missing estrutural (Honor 100%)."),
    ("processor_family", "categórica", "Família do SoC (8 níveis). Substitui 217 strings."),
    ("processor_tier", "categórica ordinal", "Faixa: flagship, intermediario_alto, intermediario, entrada."),
    ("processor_orig", "texto original", "String crua. Não entra no modelo."),
    ("processor_norm", "texto", "String sem prefixo Qualcomm/MediaTek. Auditoria."),
    ("front_mp", "numérica", "Maior MP da frontal. '12MP / 4K' → 12; 4K não é sensor."),
    ("front_n", "numérica/fator", "Nº de sensores frontais. Dual prefixa n=2 mesmo com um token MP."),
    ("front_4k", "dummy", "1 se a string traz 4K. Não usar no modelo principal (quase dummy de iPhone Pro)."),
    ("back_mp_main", "numérica", "Maior MP da traseira (sensor principal), não o 2 MP de profundidade."),
    ("back_n", "numérica/fator", "Nº de sensores traseiros com MP > 2 (ignora macro/depth de 2 MP)."),
    ("back_n_raw", "numérica", "Contagem crua de tokens MP, inclusive 2 MP. Diagnóstico."),
    ("back_has_telephoto", "dummy", "1 só se o texto cita telephoto/periscope (15 linhas). Opcional."),
    ("back_has_ultrawide", "dummy", "1 só se o texto cita ultrawide. Opcional; cobertura baixa."),
    ("is_fold", "dummy", "Dobrável (dicionário: Z Fold/Flip, Razr, Find N, Mate X/XT, Magic V, OnePlus Open, Galaxy W21/W22, etc.)."),
    ("is_tablet", "dummy", "Tablet por nome (Pad/Tab/iPad) ou tela ≥ 8\", excluindo fold."),
    ("form_factor", "categórica", "foldable / tablet / phone. Prioridade fold > tablet > phone."),
]


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for row in rows:
            out = {}
            for k in fieldnames:
                v = row.get(k, "")
                out[k] = "" if v is None else v
            w.writerow(out)


def validate(rows: list[dict]) -> list[str]:
    msgs = []
    assert len(rows) == 915, len(rows)
    msgs.append("n = 915 (nenhuma linha descartada)")

    unclassified = [r for r in rows if r["processor_tier"] == "nao_classificado"]
    assert not unclassified, [r["processor_orig"] for r in unclassified]
    msgs.append("todos os processadores têm família e faixa")

    outro = [r for r in rows if r["processor_family"] == "Outro"]
    assert not outro, [r["processor_orig"] for r in outro]

    # 12MP / 4K não vira segunda câmera
    k4 = [r for r in rows if r["front_4k"] == 1]
    assert all(r["front_n"] == 1 and r["front_mp"] == 12 for r in k4), "parse 4K"
    msgs.append(f"front 4K: {len(k4)} linhas com front_n=1 e front_mp=12")

    dual = [r for r in rows if "Dual" in r["front_camera_orig"]]
    assert all(r["front_n"] == 2 for r in dual)
    msgs.append(f"front Dual: {len(dual)} linhas com front_n=2")

    # Mate XT é fold, não tablet
    xt = [r for r in rows if "Mate XT" in r["model_name"]]
    assert xt and all(r["is_fold"] == 1 and r["is_tablet"] == 0 for r in xt)
    msgs.append("Huawei Mate XT classificado como foldable")

    pad = [r for r in rows if "MatePad" in r["model_name"]]
    assert pad and all(r["is_tablet"] == 1 and r["is_fold"] == 0 for r in pad)
    msgs.append("Huawei MatePad classificado como tablet")

    mini = [r for r in rows if "iPad Mini" in r["model_name"]]
    assert mini and all(r["is_tablet"] == 1 for r in mini)
    msgs.append("iPad Mini (7.9\") classificado como tablet pelo nome")

    zf = [r for r in rows if re.search(r"Z Fold", r["model_name"], re.IGNORECASE)]
    assert zf and all(r["is_fold"] == 1 and r["is_tablet"] == 0 for r in zf)
    msgs.append(f"Galaxy Z Fold: {len(zf)} foldable, não tablet")

    x2 = [r for r in rows if r["model_name"] == "Mate X2"]
    assert x2 and x2[0]["is_fold"] == 1 and x2[0]["is_tablet"] == 0
    msgs.append("Mate X2 (8.0\" unfolded) é fold, não tablet")

    # Dobráveis cujo nome não traz "fold" nem "flip". W21 e W22 são o Z Fold2 e o Z Fold3 da China.
    sem_pista = [r for r in rows if re.search(r"OnePlus Open|Galaxy W2[12]", r["model_name"])]
    assert len(sem_pista) == 3 and all(r["is_fold"] == 1 for r in sem_pista)
    msgs.append("OnePlus Open, Galaxy W21 e W22 classificados como dobráveis")

    prices = [r["price_usd"] for r in rows]
    assert min(prices) == 79 and max(prices) == 2799
    msgs.append("preço: min 79, max 2799")

    dual_ram = [r for r in rows if r["ram_dual"] == 1]
    assert len(dual_ram) == 2 and all(r["ram_gb"] is None for r in dual_ram)
    msgs.append("RAM dual: 2 linhas com ram_gb vazio")

    return msgs


def processor_map(rows: list[dict]) -> list[dict]:
    counts = Counter(r["processor_orig"] for r in rows)
    seen = {}
    out = []
    for r in rows:
        p = r["processor_orig"]
        if p in seen:
            continue
        seen[p] = True
        out.append(
            {
                "processor_orig": p,
                "processor_norm": r["processor_norm"],
                "processor_family": r["processor_family"],
                "processor_tier": r["processor_tier"],
                "n": counts[p],
            }
        )
    out.sort(key=lambda x: (x["processor_family"], x["processor_tier"], x["processor_orig"]))
    return out


def main() -> None:
    raw = load_raw()
    if len(raw) != 915:
        raise SystemExit(f"esperado 915 linhas, obtido {len(raw)}")
    rows = transform(raw)
    msgs = validate(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    fields = list(rows[0].keys())
    write_csv(OUT_DIR / "celulares_tratados.csv", rows, fields)

    # recorte explícito para modelagem (mesmas 915 linhas).
    # ram_gb=10 e storage_gb=0 nas linhas que no tratado ficam vazias,
    # para o OLS não dropar observação.
    #
    # log_ram e log_front_mp existem porque o modelo é log-log nas duas
    # variáveis de capacidade: o ganho por GB cai conforme a memória cresce
    # (0,25 por GB aos 4 GB contra 0,06 aos 12), e a reta em nível força um
    # coeficiente único que erra nas duas pontas. Ver docs/modelo.md.
    model_rows = []
    for r in rows:
        m = {k: r[k] for k in MODEL_COLS if k in r}
        if m["ram_gb"] is None:
            m["ram_gb"] = 10.0
        if m["storage_gb"] is None:
            m["storage_gb"] = 0.0
        m["log_ram"] = math.log(m["ram_gb"])
        m["log_front_mp"] = math.log(m["front_mp"])
        model_rows.append(m)
    write_csv(OUT_DIR / "celulares_modelo.csv", model_rows, MODEL_COLS)

    pmap = processor_map(rows)
    write_csv(
        OUT_DIR / "mapeamento_processadores.csv",
        pmap,
        ["processor_orig", "processor_norm", "processor_family", "processor_tier", "n"],
    )
    write_csv(
        OUT_DIR / "dicionario_variaveis.csv",
        [{"variavel": a, "tipo": b, "definicao": c} for a, b, c in DICTIONARY],
        ["variavel", "tipo", "definicao"],
    )

    print("OK: 915 linhas tratadas. Planilha original não foi alterada.")
    print(f"  {OUT_DIR / 'celulares_tratados.csv'}")
    print(f"  {OUT_DIR / 'celulares_modelo.csv'}")
    print(f"  {OUT_DIR / 'mapeamento_processadores.csv'}")
    print(f"  {OUT_DIR / 'dicionario_variaveis.csv'}")
    print("\nChecagens:")
    for m in msgs:
        print(" ", m)
    print("\nform_factor:", Counter(r["form_factor"] for r in rows))
    print("processor_family:", Counter(r["processor_family"] for r in rows))
    print("processor_tier:", Counter(r["processor_tier"] for r in rows))
    print("storage_missing:", sum(r["storage_missing"] for r in rows))
    print("company_group iQOO->Vivo n Vivo:", sum(1 for r in rows if r["company_group"] == "Vivo"))


if __name__ == "__main__":
    main()
