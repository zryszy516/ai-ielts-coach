import re
from collections import Counter
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import LearningMaterial, MaterialChunk


MODULE_TERMS = {
    "Listening": {"listening", "听力", "map", "地图", "distractor", "干扰", "transcript"},
    "Reading": {"reading", "阅读", "true", "false", "not given", "判断", "定位", "同义替换"},
    "Writing": {"writing", "写作", "task 1", "task 2", "作文", "观点", "段落", "grammar", "lexical"},
    "Speaking": {"speaking", "口语", "part 1", "part 2", "part 3", "fluency", "流利", "pronunciation"},
    "Vocabulary": {"vocabulary", "词汇", "collocation", "搭配", "expression", "表达"},
}


def chunk_text(content: str, max_chars: int = 520) -> list[str]:
    paragraphs = [item.strip() for item in re.split(r"\n\s*\n", content) if item.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > max_chars:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip()
    if current:
        chunks.append(current)
    if not chunks and content.strip():
        chunks.append(content.strip()[:max_chars])
    return chunks


def extract_keywords(text: str, limit: int = 18) -> str:
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}|[\u4e00-\u9fff]{2,}", text.lower())
    ignored = {"the", "and", "for", "with", "that", "this", "you", "are", "ielts"}
    common = [word for word, _ in Counter(token for token in tokens if token not in ignored).most_common(limit)]
    return ",".join(common)


def create_material(
    db: Session,
    title: str,
    module: str,
    material_type: str,
    source: str,
    content: str,
    is_active: bool = True,
) -> LearningMaterial:
    material = LearningMaterial(
        title=title,
        module=module,
        material_type=material_type,
        source=source,
        content=content.strip(),
        is_active=is_active,
    )
    db.add(material)
    db.flush()
    rebuild_chunks(db, material)
    db.commit()
    db.refresh(material)
    return material


def rebuild_chunks(db: Session, material: LearningMaterial) -> None:
    db.query(MaterialChunk).filter(MaterialChunk.material_id == material.id).delete()
    for index, chunk in enumerate(chunk_text(material.content), start=1):
        db.add(
            MaterialChunk(
                material_id=material.id,
                chunk_index=index,
                module=material.module,
                title=material.title,
                content=chunk,
                keywords=extract_keywords(f"{material.title}\n{chunk}"),
            )
        )


def search_material_chunks(db: Session, query: str, modules: Optional[list[str]] = None, limit: int = 4) -> list[MaterialChunk]:
    query_text = query.lower()
    query_terms = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,}|[\u4e00-\u9fff]{2,}", query_text))
    candidate_modules = set(modules or [])
    for module, terms in MODULE_TERMS.items():
        if any(term in query_text for term in terms):
            candidate_modules.add(module)

    chunks = db.query(MaterialChunk).join(LearningMaterial).filter(LearningMaterial.is_active.is_(True)).all()
    scored: list[tuple[int, MaterialChunk]] = []
    for chunk in chunks:
        haystack = f"{chunk.title}\n{chunk.module}\n{chunk.keywords}\n{chunk.content}".lower()
        score = sum(3 for term in query_terms if term in haystack)
        if chunk.module in candidate_modules:
            score += 5
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: (item[0], item[1].id), reverse=True)
    return [chunk for _, chunk in scored[:limit]]


def format_retrieved_context(chunks: list[MaterialChunk]) -> str:
    if not chunks:
        return "未检索到相关资料。"
    lines = []
    for chunk in chunks:
        lines.append(f"资料：{chunk.title}（{chunk.module} / {chunk.chunk_index}）\n{chunk.content}")
    return "\n\n---\n\n".join(lines)
