"""Chunking: dividir documentos em pedaços pequenos o bastante para busca e para caber no prompt."""
import re


def chunk_fixed(text: str, size: int, overlap: int) -> list[str]:
    """Estratégia ingênua: janelas de N caracteres, com sobreposição.
    Simples, mas corta frases e tabelas no meio."""
    chunks = []
    step = size - overlap
    for start in range(0, len(text), step):
        piece = text[start:start + size].strip()
        if piece:
            chunks.append(piece)
        if start + size >= len(text):
            break
    return chunks


def chunk_by_paragraphs(text: str, size: int) -> list[str]:
    """Estratégia estrutural: agrupa parágrafos até o limite de tamanho, sem quebrar
    no meio de um parágrafo, e prefixa cada chunk com o título e a seção de onde veio.

    O prefixo é importante: um chunk "- Motor: 2 anos." sozinho não diz que é sobre
    garantia. Com "Política de Garantia > Prazos de garantia" na frente, o embedding fica
    muito mais preciso.
    """
    title = ""
    section = ""
    chunks = []
    current: list[str] = []

    def breadcrumb() -> str:
        return " > ".join(p for p in (title, section) if p)

    def flush():
        if current:
            chunks.append(f"[{breadcrumb()}]\n" + "\n\n".join(current))
            current.clear()

    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if paragraph.startswith("# "):
            flush()
            title = paragraph[2:].strip()
            continue
        if paragraph.startswith("## "):
            flush()
            # um cabeçalho pode vir colado ao conteúdo (sem linha em branco)
            lines = paragraph.split("\n", 1)
            section = lines[0][3:].strip()
            if len(lines) == 1:
                continue
            paragraph = lines[1].strip()

        current_size = sum(len(p) for p in current)
        if current and current_size + len(paragraph) > size:
            flush()
        current.append(paragraph)

    flush()
    return chunks
