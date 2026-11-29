from collections import Counter
import csv
import hashlib
import io
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from .core import (
    ROOT, SOURCE_TAKEOUT, csv_video_id, directory, get, history, integers, local_time, main,
    norm, playlists, report, sao_paulo, series, table, tables, timestamp,
)


def channel_key(url, name):
    try:
        data = urlsplit(url or "")
        if data.hostname in {"www.youtube.com", "youtube.com", "music.youtube.com"}:
            if data.path.startswith("/channel/"):
                return data.path.rstrip("/").rsplit("/", 1)[1]
            if data.path.startswith(("/@", "/c/", "/user/")):
                return data.path.rstrip("/").casefold()
    except ValueError:
        pass
    return "name:" + hashlib.sha256(name.encode()).hexdigest() if name else None


def channel(db, key, title):
    if key:
        db.execute("INSERT INTO channel VALUES (?, ?) ON CONFLICT(id) DO UPDATE "
                   "SET title=coalesce(channel.title, excluded.title)", (key, title))
    return key


def video(db, key, title=None, channel_id=None):
    if key:
        db.execute("INSERT INTO video (id, title, channel_id) VALUES (?, ?, ?) "
                   "ON CONFLICT(id) DO UPDATE SET title=coalesce(video.title, excluded.title), "
                   "channel_id=coalesce(video.channel_id, excluded.channel_id)", (key, title, channel_id))
    return key


def load_takeout(db, root):
    audit = Counter()
    zone = sao_paulo()
    for row in history(root):
        kind, status = row["kind"], row["status"]
        audit[f"history.{kind}.input"] += 1
        if row["platform"] != "video":
            audit[f"history.{kind}.{row['platform']}"] += 1
            continue
        audit[f"history.{kind}.{status}"] += 1
        at = row.get("at")
        local = at.astimezone(zone) if at else None
        title = row.get("title") if status == "valid" and kind == "watch" else None
        name = row.get("channel") if status == "valid" else None
        chan = channel(db, channel_key(row.get("channel_url"), name), name) if name else None
        vid = video(db, row.get("video_id"), title, chan) if status == "valid" else None
        db.execute("INSERT INTO activity VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (row["id"], kind, status, local.date().isoformat() if local else None,
                    local.hour if local else None, at.isoformat() if at else None, vid, chan, title))

    for _, fields, rows in tables(root, "canais", "channels"):
        audit["channels.input"] += len(rows)
        for row in rows:
            channel(db, get(row, "iddocanal", "channelid"),
                    get(row, "titulodocanaloriginal", "channeltitleoriginal"))

    for _, _, rows in tables(root, "inscricoes", "subscriptions"):
        audit["subscriptions.input"] += len(rows)
        for row in rows:
            title = get(row, "titulodocanal", "channeltitle")
            key = get(row, "iddocanal", "channelid") or channel_key(get(row, "urldocanal", "channelurl"), title)
            if key:
                channel(db, key, title)
                db.execute("INSERT OR IGNORE INTO subscription VALUES (?)", (key,))
            else:
                audit["subscriptions.invalid"] += 1

    for _, fields, rows in tables(root, "metadadosdovideo", "videometadata"):
        audit["video_metadata.input"] += len(rows)
        if not fields.intersection({"duracaoaproximadams", "approximatevideodurationms", "videodurationms"}):
            audit["video_metadata.auxiliary"] += len(rows)
            continue
        for row in rows:
            key = csv_video_id(row)
            if not key:
                audit["video_metadata.invalid"] += 1
                continue
            chan = channel(db, get(row, "iddocanal", "channelid"), None)
            video(db, key, get(row, "titulodovideooriginal", "videotitleoriginal"), chan)
            at = timestamp(get(row, "carimbodedatahoradepublicacaodovideo", "videopublishtimestamp"))
            db.execute("UPDATE video SET owned=1, published_utc=?, duration_ms=?, visibility=?, category=? "
                       "WHERE id=?", (at.isoformat() if at else None,
                                      integers(get(row, "duracaoaproximadams", "approximatevideodurationms", "videodurationms")),
                                      get(row, "privacidade", "privacy"), get(row, "categoriadovideo", "videocategory"), key))

    playlists_, members, unresolved = playlists(root)
    audit["playlists.metadata"] = len(playlists_)
    audit["playlists.items"] = len(members)
    audit["playlists.unresolved_file"] = unresolved
    audit["playlists.unresolved_item"] = sum(member[0] is None for member in members)
    db.executemany("INSERT INTO playlist VALUES (?, ?, ?)", playlists_)
    for key, vid, added, pos in members:
        db.execute("INSERT INTO playlist_member (playlist_id, video_id, at_utc, source_row) VALUES (?, ?, ?, ?)",
                   (key, video(db, vid), added, pos))

    for kind, folders, ids, dates in (
        ("comment", ("comentarios", "comments"), ("iddocomentario", "commentid"),
         ("carimbodedatahoraemqueocomentariofoicriado", "commentcreationtimestamp")),
        ("chat", ("chatsaovivo", "livechat"), ("iddochataovivo", "livechatid"),
         ("marcacaodetempodacriacaodochataovivo", "livechatcreationtimestamp")),
    ):
        for _, _, rows in tables(root, *folders):
            audit[kind + ".input"] += len(rows)
            for row in rows:
                key = get(row, *ids)
                if not key:
                    audit[kind + ".invalid"] += 1
                    continue
                at = timestamp(get(row, *dates))
                local = at.astimezone(zone).date().isoformat() if at else None
                cursor = db.execute("INSERT OR IGNORE INTO interaction VALUES (?, ?, ?, ?, ?)",
                                    (kind, key, video(db, csv_video_id(row)), at.isoformat() if at else None, local))
                audit[kind + (".loaded" if cursor.rowcount else ".duplicate")] += 1
                if not at:
                    audit[kind + ".date_missing"] += 1
    folder = directory(root, "videos")
    if folder:
        media = [(path.stat().st_size,) for path in sorted(folder.glob("*.mp4"))
                 if path.is_file() and path.resolve().is_relative_to(root.resolve())]
        db.executemany("INSERT INTO media (bytes) VALUES (?)", media)
        audit["media.files"] = len(media)
    return audit


def scalar(db, sql):
    return db.execute(sql).fetchone()[0]


def personal_report(db, audit):
    metrics = [
        ["Visualizações registradas", scalar(db, "SELECT count(*) FROM organic_activity WHERE kind='watch'")],
        ["Vídeos identificados", scalar(db, "SELECT count(*) FROM watched_videos")],
        ["Pesquisas registradas", scalar(db, "SELECT count(*) FROM organic_activity WHERE kind='search'")],
        ["Inscrições", scalar(db, "SELECT count(*) FROM subscription")],
        ["Vídeos próprios", scalar(db, "SELECT count(*) FROM video WHERE owned=1")],
        ["Eventos Google Ads", scalar(db, "SELECT count(*) FROM activity WHERE status='ads'")],
    ]
    charts = [
        series("Visualizações por semana", "Semana a partir de", "Eventos", db.execute(
            "SELECT week, events FROM weekly_activity WHERE kind='watch' ORDER BY week")),
        series("Horários mais ativos", "Hora local", "Eventos", db.execute(
            "SELECT printf('%02d:00',hour_local),count(*) FROM organic_activity WHERE kind='watch' "
            "GROUP BY hour_local ORDER BY hour_local")),
        series("Canais mais vistos", "Canal", "Eventos", db.execute(
            "SELECT coalesce(c.title,'Canal sem título'),count(*) AS total FROM organic_activity a "
            "JOIN channel c ON c.id=a.channel_id WHERE a.kind='watch' "
            "GROUP BY c.id ORDER BY total DESC, c.title LIMIT 10")),
    ]
    tables_ = [
        table("Vídeos com mais atividade", ["Vídeo", "Eventos"], db.execute(
            "SELECT title,events FROM watched_videos ORDER BY events DESC,title LIMIT 100")),
        table("Atividade por mês", ["Mês", "Visualizações", "Pesquisas"], db.execute(
            "SELECT substr(date_local,1,7), sum(kind='watch'),sum(kind='search') FROM organic_activity "
            "GROUP BY 1 ORDER BY 1")),
        table("Inscrições", ["Canal"], db.execute(
            "SELECT coalesce(c.title,'Canal sem título') FROM subscription s JOIN channel c ON c.id=s.channel_id "
            "ORDER BY 1 COLLATE NOCASE")),
        table("Comentários e chats", ["Mês", "Comentários", "Chats"], db.execute(
            "SELECT coalesce(substr(date_local,1,7),'Data indisponível'),sum(kind='comment'),sum(kind='chat') "
            "FROM interaction GROUP BY 1 ORDER BY 1")),
        table("Publicações próprias", ["Vídeo", "Publicação UTC", "Duração (s)", "Visibilidade"], db.execute(
            "SELECT title,published_utc,round(duration_ms/1000.0,1),visibility FROM video WHERE owned=1 "
            "ORDER BY published_utc DESC,title")),
        table("Playlists", ["Playlist", "Visibilidade", "Itens associados"], db.execute(
            "SELECT p.title,p.visibility,count(m.id) FROM playlist p LEFT JOIN playlist_member m "
            "ON m.playlist_id=p.id GROUP BY p.id ORDER BY 3 DESC, p.title")),
        table("Inventário de mídia", ["Arquivos MP4", "Tamanho (GiB)"], db.execute(
            "SELECT count(*),round(coalesce(sum(bytes),0)/1073741824.0,2) FROM media")),
    ]
    lo, hi = db.execute("SELECT min(date_local), max(date_local) FROM activity").fetchone()
    return report("Foco Vídeo", "video", "takeout", {**SOURCE_TAKEOUT, "period": f"{lo or '—'} a {hi or '—'}"},
                  "Seu histórico de atividade no YouTube, com canais, inscrições, publicações e playlists.",
                  metrics, charts, tables_, sorted(audit.items()))


def public_rows(source):
    if source.suffix.lower() == ".zip":
        with ZipFile(source) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
            if len(names) != 1:
                raise ValueError("A fonte pública deve conter exatamente um CSV.")
            with archive.open(names[0]) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
                yield from csv.DictReader(text)
    else:
        with source.open(encoding="utf-8-sig", newline="") as text:
            yield from csv.DictReader(text)


def seconds(value):
    parsed = integers(value)
    if parsed is not None:
        return parsed
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match or not any(match.groups()):
        return None
    hour, minutes, sec = (int(unit or 0) for unit in match.groups())
    return hour * 3600 + minutes * 60 + sec


def load_demo(db, source):
    audit = Counter()
    for index, raw in enumerate(public_rows(source), start=1):
        row = {norm(k): v for k, v in raw.items() if k}
        audit["Linhas da fonte"] += 1
        vid = get(row, "videoid", "id", "videoidentifier") or f"source-row-{index}"
        title = get(row, "title", "videotitle")
        category = get(row, "category", "categoryname", "categoryid", "videocategory")
        published = timestamp(get(row, "publishedat", "publisheddate", "publicationtimestamp",
                                  "publishedtime", "published", "uploaddate", "publishedatheadline"))
        values = [integers(get(row, *aliases)) for aliases in (
            ("viewcount", "views", "videoviews", "viewsnumber"),
            ("likecount", "likes", "videolikes"),
            ("commentcount", "comments", "videocomments"),
        )]
        if not title and not category and all(value is None for value in values):
            audit["Linhas inválidas"] += 1
            continue
        insert = db.execute("INSERT OR IGNORE INTO public_video VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (vid, title, get(row, "channeltitle", "channelname", "channel", "channelid"),
                             category, published.date().isoformat() if published else None, *values,
                             seconds(get(row, "durationseconds", "duration", "videoduration"))))
        audit["Vídeos importados" if insert.rowcount else "IDs duplicados"] += 1
    if not scalar(db, "SELECT count(views) FROM public_video"):
        raise ValueError("A fonte pública não apresentou contagens de visualizações válidas.")
    return audit


def demo_report(db, audit, manifest):
    metrics = [
        ["Vídeos da amostra", scalar(db, "SELECT count(*) FROM public_video")],
        ["Canais identificados", scalar(db, "SELECT count(DISTINCT channel) FROM public_video")],
        ["Visualizações no recorte", scalar(db, "SELECT sum(views) FROM public_video")],
        ["Curtidas no recorte", scalar(db, "SELECT sum(likes) FROM public_video")],
        ["Comentários no recorte", scalar(db, "SELECT sum(comments) FROM public_video")],
    ]
    for field, label in (("views", "visualizações"), ("likes", "curtidas"), ("comments", "comentários"),
                         ("published", "data de publicação")):
        audit[f"Vídeos sem {label}"] = scalar(db, "SELECT count(*) FROM public_video WHERE " + field + " IS NULL")
    charts = [
        series("Visualizações por categoria", "Categoria", "Visualizações", db.execute(
            "SELECT label,views FROM engagement_by_category WHERE views IS NOT NULL ORDER BY views DESC LIMIT 10")),
        series("Vídeos por ano de publicação", "Ano", "Vídeos", db.execute(
            "SELECT substr(published,1,4),count(*) FROM public_video WHERE published IS NOT NULL GROUP BY 1 ORDER BY 1")),
        series("Canais por visualizações", "Canal", "Visualizações", db.execute(
            "SELECT channel,sum(views) AS total FROM public_video WHERE channel IS NOT NULL AND views IS NOT NULL "
            "GROUP BY channel ORDER BY total DESC,channel LIMIT 10")),
    ]
    tables_ = [
        table("Engajamento por categoria", ["Categoria", "Vídeos", "Visualizações", "Curtidas", "Comentários", "Curtidas por 100 visualizações"],
              db.execute("SELECT label,videos,views,likes,comments,round(pct_likes,2) FROM engagement_by_category ORDER BY views DESC")),
        table("Vídeos em destaque", ["Vídeo", "Canal", "Categoria", "Visualizações", "Curtidas"], db.execute(
            "SELECT title,channel,category,views,likes FROM public_video WHERE views IS NOT NULL ORDER BY views DESC,id LIMIT 100")),
    ]
    return report("Foco Vídeo", "video", "demo", manifest,
                  "Compare categorias e canais em uma amostra de vídeos públicos do YouTube.",
                  metrics, charts, tables_, sorted(audit.items()))


def build(source, staged, mode, manifest):
    db = sqlite3.connect(staged / "foco-video.sqlite")
    try:
        sql = "schema.sql" if mode == "takeout" else "demo.sql"
        db.executescript((ROOT / "sql" / sql).read_text(encoding="utf-8"))
        with db:
            if mode == "takeout":
                return personal_report(db, load_takeout(db, source))
            return demo_report(db, load_demo(db, source), manifest)
    finally:
        db.close()


if __name__ == "__main__":
    main(build, 8765)
