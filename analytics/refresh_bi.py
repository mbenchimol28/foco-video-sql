from collections import Counter
import re
from contextlib import closing

from .source_files import public_rows, seconds
from .bi_data import COLUMNS, event, extract
from .core import csv_video_id, directory, get, history, integers, norm, playlists, tables, timestamp


STATUS = {"valid": "Válido", "ads": "Google Ads", "invalid": "Inválido", "excluded": "Fora da análise"}
CATEGORY = {
    "1": "Cinema e animação", "2": "Autos e veículos", "10": "Música", "15": "Animais",
    "17": "Esportes", "19": "Viagens e eventos", "20": "Games", "22": "Pessoas e blogs",
    "23": "Comédia", "24": "Entretenimento", "25": "Notícias e política",
    "26": "Tutoriais e estilo", "27": "Educação", "28": "Ciência e tecnologia", "29": "Terceiro setor",
}


# Editorial classification of titles in the history, separate from YouTube categories.
TOPICS = {
    "Música": r"\b(?:videoclipe|lyric video|lyrics|official music video|official audio|karaok[eê]|ac[úu]stico|remix)\b",
    "Games": r"\b(?:gameplay|playthrough|speedrun|walkthrough|detonado)\b",
    "Esportes": r"\b(?:gols|gol do|melhores momentos|futebol|campeonato brasileiro|ufc|basquete)\b",
    "Tutoriais": r"\b(?:como (?:fazer|criar|usar|instalar|configurar)|tutorial|passo a passo)\b",
    "Notícias": r"\b(?:telejornal|notici[aá]rio|jornal nacional|breaking news)\b",
    "Podcasts": r"\b(?:podcast|videocast)\b",
}


def video_topic(title):
    if title:
        matches = [topic for topic, pattern in TOPICS.items() if re.search(pattern, title, re.IGNORECASE)]
        if len(matches) == 1:
            return matches[0]
    return "Sem classificação"


def takeout(source):
    rows = []
    audit = Counter()
    for row in history(source):
        audit["Histórico de " + ("visualização" if row["kind"] == "watch" else "pesquisa")] += 1
        if row["platform"] != "video":
            audit["Registros de Music ou plataforma indefinida"] += 1
            continue
        watch = row["kind"] == "watch"
        valid = row["status"] == "valid"
        title = row.get("title") if valid and watch else None
        channel = row.get("channel") if valid and watch else None
        event(rows, "Visualização" if watch else "Pesquisa", at=row.get("at"), state=STATUS[row["status"]],
              ConteudoID=row.get("video_id") if valid else None,
              Titulo=title, Origem=channel, Canal=channel,
              Tema=video_topic(title) if watch and valid else None,
              Categoria="Consumo")
    for _, _, data in tables(source, "inscricoes", "subscriptions"):
        for row in data:
            channel = get(row, "titulodocanal", "channeltitle")
            event(rows, "Inscrição", Origem=channel, Canal=channel, Categoria="Acervo")
    for _, fields, data in tables(source, "metadadosdovideo", "videometadata"):
        if "duracaoaproximadams" not in fields:
            audit["Metadados auxiliares de vídeos"] += len(data)
            continue
        for row in data:
            duration = integers(get(row, "duracaoaproximadams"))
            at = timestamp(get(row, "carimbodedatahoradepublicacaodovideo"))
            event(rows, "Vídeo próprio", day=at.date() if at else None, ConteudoID=csv_video_id(row),
                  Titulo=get(row, "titulodovideooriginal"), Origem=get(row, "privacidade"),
                  Duracao=round(duration / 1000) if duration is not None else None, Categoria="Acervo")
    for kind, aliases, dates in (
        ("Comentário", ("comentarios", "comments"), ("carimbodedatahoraemqueocomentariofoicriado", "commentcreationtimestamp")),
        ("Chat", ("chatsaovivo", "livechat"), ("marcacaodetempodacriacaodochataovivo", "livechatcreationtimestamp")),
    ):
        for _, _, data in tables(source, *aliases):
            for row in data:
                event(rows, kind, at=get(row, *dates), ConteudoID=csv_video_id(row), Categoria="Participação")
    meta, members, unmatched = playlists(source)
    counts = Counter(key for key, _, _, _ in members)
    for key, title, visibility in meta:
        event(rows, "Playlist", Titulo=title, Origem=visibility, Categoria="Acervo", Quantidade=counts[key])
    audit["Arquivos de playlist sem vínculo"] = unmatched
    audit["Itens de playlist sem vínculo"] = counts[None]
    folder = directory(source, "videos")
    if folder:
        for path in sorted(folder.glob("*.mp4")):
            if path.is_file() and path.resolve().is_relative_to(source):
                event(rows, "MP4", Categoria="Acervo", Quantidade=path.stat().st_size)
    for _, _, data in tables(source, "canais", "channels"):
        audit["Linhas dos cadastros de canais"] += len(data)
    return rows, dict(audit)


def demo(source):
    rows = []
    audit = Counter()
    seen = set()
    for record in public_rows(source):
        audit["Linhas do CSV"] += 1
        values = {norm(key): value for key, value in record.items() if key}
        key = get(values, "videoid")
        if not key or key in seen:
            audit["Linhas descartadas ou repetidas"] += 1
            continue
        seen.add(key)
        category_key = get(values, "categoryid")
        at = timestamp(get(values, "publishedat"))
        genre = CATEGORY.get(category_key, f"Categoria {category_key}" if category_key else "Indefinida")
        event(rows, "Vídeo público", day=at.date() if at else None, ConteudoID=key,
              Titulo=get(values, "title"), Origem=get(values, "channeltitle"), Album=get(values, "query"),
              Canal=get(values, "channeltitle"), Categoria=genre, Tema=genre,
              Visualizacoes=integers(get(values, "viewcount")), Curtidas=integers(get(values, "likecount")),
              Comentarios=integers(get(values, "commentcount")), Duracao=seconds(get(values, "durationseconds")))
    return rows, dict(audit)


def prepare(source, mode):
    rows, audit = demo(source) if mode == "demo" else takeout(source)
    return rows, {"project": "Foco Vídeo", "theme": "video", "engine": "PostgreSQL", "audit": audit}


def in_postgres(rows, mode, config):
    import psycopg
    names = ", ".join(f'"{name}"' for name in COLUMNS)
    types = {"int64": "bigint", "dateTime": "date", "string": "text"}
    schema = ", ".join(f'"{name}" {types[ty]}' for name, ty in COLUMNS.items())
    connection = dict(host="127.0.0.1", port=15465, dbname="portfolio_" + mode,
                      sslmode="disable", connect_timeout=6)
    with psycopg.connect(**connection, user="loader_" + mode, password=config[f"DB_{mode.upper()}_LOADER"]) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(135917)")
            cur.execute(f'CREATE TABLE IF NOT EXISTS report.fato ({schema}, PRIMARY KEY ("Linha"))')
            for name in ("Artista", "Canal", "Tema"):
                cur.execute(f'ALTER TABLE report.fato ADD COLUMN IF NOT EXISTS "{name}" text')
            cur.execute("TRUNCATE report.fato")
            with cur.copy(f"COPY report.fato ({names}) FROM STDIN") as pipe:
                for row in rows:
                    pipe.write_row(tuple(row[key] for key in COLUMNS))
            cur.execute('CREATE INDEX IF NOT EXISTS report_date_type ON report.fato ("Data", "Tipo")')
            cur.execute('CREATE OR REPLACE VIEW report.coortes AS '
                        'SELECT "Tipo", "Estado", "Categoria", count(*) AS ocorrencias, '
                        'sum("Visualizacoes") AS visualizacoes FROM report.fato GROUP BY 1,2,3')
    with psycopg.connect(**connection, user="reader_" + mode, password=config[f"DB_{mode.upper()}_READER"]) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT "Tipo", sum(ocorrencias) FROM report.coortes GROUP BY 1')
            groups = dict(cur.fetchall())
            cur.execute(f'SELECT {names} FROM report.fato ORDER BY "Linha"')
            extracted = []
            for row in cur:
                item = dict(zip(COLUMNS, row))
                if item["Data"]:
                    item["Data"] = item["Data"].isoformat()
                extracted.append(item)
    return extracted, groups


if __name__ == "__main__":
    extract(prepare, in_postgres)
