#!/usr/bin/env python3
"""Render HOW_IT_WORKS.md into USER-MANUAL.html using the bundled template."""

from __future__ import annotations

import argparse
import html
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


SECTION_SLOTS = {
    "In Plain Terms": ("in_plain_terms_html", "in-plain-terms"),
    "What This Project Does": ("what_this_project_does_html", "what-this-project-does"),
    "How It's Organized": ("how_its_organized_html", "how-its-organized"),
    "How It Runs": ("how_it_runs_html", "how-it-runs"),
    "Today": ("today_html", "today"),
    "The Core Flow": ("the_core_flow_html", "the-core-flow"),
    "Key Concepts & Patterns": ("key_concepts_patterns_html", "key-concepts-patterns"),
    "How to Work on It": ("how_to_work_on_it_html", "how-to-work-on-it"),
    "What to Know Before Changing Things": (
        "what_to_know_before_changing_things_html",
        "what-to-know-before-changing-things",
    ),
    "Registry": ("registry_html", "registry"),
    "Assumptions": ("assumptions_html", "assumptions"),
    "Configurables": ("configurables_html", "configurables"),
    "Update Protocol": ("update_protocol_html", "update-protocol"),
    "Toolchain": ("toolchain_html", "toolchain"),
    "Wiring map": ("wiring_map_html", "wiring-map"),
    "Wiring Map": ("wiring_map_html", "wiring-map"),
    "Features": ("features_html", "features"),
}

STATUS_VALUES = {"active", "pending", "stub", "deprecated"}
SAFE_LINK_SCHEMES = {"", "http", "https", "mailto"}


def strip_comments(markdown: str) -> str:
    chunks: list[str] = []
    outside: list[str] = []
    fence = False

    def flush_outside() -> None:
        if outside:
            text = "\n".join(outside)
            text = re.sub(r"<!--\s*how-it-works-meta[\s\S]*?-->", "", text, flags=re.I)
            text = re.sub(r"<!--[\s\S]*?-->", "", text)
            chunks.append(text)
            outside.clear()

    for line in markdown.splitlines():
        if line.strip().startswith("```"):
            if not fence:
                flush_outside()
                fence = True
            else:
                fence = False
            chunks.append(line)
            continue
        if fence:
            chunks.append(line)
        else:
            outside.append(line)

    flush_outside()
    return "\n".join(chunks)


def parse_manual(markdown: str) -> tuple[str, str, dict[str, str]]:
    markdown = strip_comments(markdown).replace("\r\n", "\n")
    title_match = re.search(r"^#\s+(.+?)\s*$", markdown, flags=re.M)
    title = title_match.group(1).strip() if title_match else "How It Works"

    after_title = markdown[title_match.end() :] if title_match else markdown
    summary_lines = []
    for line in after_title.splitlines():
        if not line.strip() and not summary_lines:
            continue
        if line.startswith(">"):
            summary_lines.append(line[1:].strip())
            continue
        if summary_lines:
            break
        if line.strip():
            break
    summary = " ".join(summary_lines).strip()

    sections: dict[str, str] = {}
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", markdown, flags=re.M))
    for index, match in enumerate(matches):
        heading = match.group(1).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        body = markdown[start:end].strip()
        if heading in sections and body:
            sections[heading] = sections[heading].rstrip() + "\n\n" + body
        else:
            sections[heading] = body

    return title, summary, sections


def project_name_from_title(title: str) -> str:
    prefix = "How It Works:"
    if title.startswith(prefix):
        return title[len(prefix) :].strip()
    return title.strip()


def inline_markdown(text: str) -> str:
    placeholders: dict[str, str] = {}

    def stash(value: str) -> str:
        key = f"\u0000{len(placeholders)}\u0000"
        placeholders[key] = value
        return key

    def render_link(match: re.Match[str]) -> str:
        label = inline_markdown(match.group(1))
        url = match.group(2).strip()
        scheme = urlsplit(url).scheme.lower()
        if scheme not in SAFE_LINK_SCHEMES:
            return stash(label)
        return stash('<a href="{}">{}</a>'.format(html.escape(url, quote=True), label))

    text = re.sub(
        r"`([^`]+)`",
        lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        render_link,
        text,
    )

    escaped = html.escape(text)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<![\w])_(?=\S)([^_]+?)(?<=\S)_(?![\w])", r"<em>\1</em>", escaped)
    for key, value in placeholders.items():
        escaped = escaped.replace(html.escape(key), value)
    return escaped


def is_table_separator(line: str) -> bool:
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def render_table(lines: list[str]) -> str:
    headers = split_table_row(lines[0])
    status_index = next((i for i, cell in enumerate(headers) if cell.lower() == "status"), None)
    rows = [split_table_row(line) for line in lines[2:]]

    html_lines = ["<table>", "<thead>", "<tr>"]
    for header in headers:
        html_lines.append(f"<th>{inline_markdown(header)}</th>")
    html_lines.extend(["</tr>", "</thead>", "<tbody>"])

    for row in rows:
        html_lines.append("<tr>")
        for index, cell in enumerate(row):
            value = cell.strip().lower()
            rendered = inline_markdown(cell)
            if index == status_index and value in STATUS_VALUES:
                html_lines.append(f'<td data-status="{value}">{rendered}</td>')
            else:
                html_lines.append(f"<td>{rendered}</td>")
        html_lines.append("</tr>")

    html_lines.extend(["</tbody>", "</table>"])
    return "\n".join(html_lines)


def render_list(lines: list[str], ordered: bool) -> str:
    tag = "ol" if ordered else "ul"
    item_pattern = r"^\s*\d+\.\s+(.+)$" if ordered else r"^\s*[-*]\s+(.+)$"
    html_lines = [f"<{tag}>"]
    for line in lines:
        match = re.match(item_pattern, line)
        if match:
            html_lines.append(f"<li>{inline_markdown(match.group(1).strip())}</li>")
    html_lines.append(f"</{tag}>")
    return "\n".join(html_lines)


def render_paragraph(lines: list[str]) -> str:
    text = " ".join(line.strip() for line in lines).strip()
    return f"<p>{inline_markdown(text)}</p>" if text else ""


def markdown_to_html(markdown: str) -> str:
    lines = markdown.replace("\r\n", "\n").splitlines()
    output: list[str] = []
    paragraph: list[str] = []
    index = 0

    def flush_paragraph() -> None:
        if paragraph:
            output.append(render_paragraph(paragraph))
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if not stripped:
            flush_paragraph()
            index += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            index += 1
            code_lines = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            code = html.escape("\n".join(code_lines))
            output.append(f"<pre><code>{code}</code></pre>")
            continue

        if re.match(r"^#{3,6}\s+", stripped):
            flush_paragraph()
            level = min(len(stripped) - len(stripped.lstrip("#")), 4)
            text = stripped[level:].strip()
            output.append(f"<h{level}>{inline_markdown(text)}</h{level}>")
            index += 1
            continue

        if index + 1 < len(lines) and "|" in stripped and is_table_separator(lines[index + 1]):
            flush_paragraph()
            table_lines = [stripped, lines[index + 1].strip()]
            index += 2
            while index < len(lines) and "|" in lines[index].strip() and lines[index].strip():
                table_lines.append(lines[index].strip())
                index += 1
            output.append(render_table(table_lines))
            continue

        if re.match(r"^\s*[-*]\s+", line):
            flush_paragraph()
            list_lines = []
            while index < len(lines) and re.match(r"^\s*[-*]\s+", lines[index]):
                list_lines.append(lines[index])
                index += 1
            output.append(render_list(list_lines, ordered=False))
            continue

        if re.match(r"^\s*\d+\.\s+", line):
            flush_paragraph()
            list_lines = []
            while index < len(lines) and re.match(r"^\s*\d+\.\s+", lines[index]):
                list_lines.append(lines[index])
                index += 1
            output.append(render_list(list_lines, ordered=True))
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote_lines = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote_lines.append(lines[index].strip()[1:].strip())
                index += 1
            output.append(f"<blockquote>{render_paragraph(quote_lines)}</blockquote>")
            continue

        paragraph.append(line)
        index += 1

    flush_paragraph()
    return "\n".join(part for part in output if part)


def replace_slot(template: str, slot: str, value: str) -> str:
    return template.replace("{{" + slot + "}}", value)


def remove_section_and_nav(html_text: str, section_id: str) -> str:
    section_re = re.compile(
        r'\n?\s*<section\b(?=[^>]*\bid="' + re.escape(section_id) + r'")[\s\S]*?</section>',
        flags=re.I,
    )
    html_text = section_re.sub("", html_text)
    nav_re = re.compile(
        r'\n?\s*<li>\s*<a\b(?=[^>]*\bdata-nav-for="' + re.escape(section_id) + r'")[\s\S]*?</a>\s*</li>',
        flags=re.I,
    )
    return nav_re.sub("", html_text)


def section_id_for(heading: str, taken: set[str]) -> str:
    base = "extra-" + (re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-") or "section")
    section_id, n = base, 2
    while section_id in taken:
        section_id, n = f"{base}-{n}", n + 1
    taken.add(section_id)
    return section_id


def render_other_sections(sections: dict[str, str]) -> tuple[str, str]:
    """Render every ## section with no slot of its own, so the manual never drops one."""
    taken = {section_id for _, section_id in SECTION_SLOTS.values()}
    nav: list[str] = []
    bodies: list[str] = []
    for heading, body in sections.items():
        if heading in SECTION_SLOTS or not body.strip():
            continue
        section_id = section_id_for(heading, taken)
        title = inline_markdown(heading)
        label = html.escape(heading, quote=True)
        nav.append(
            f'          <li><a class="nav-link" href="#{section_id}" data-nav-for="{section_id}">{title}</a></li>'
        )
        bodies.append(
            f'      <section class="manual-section content-shell" id="{section_id}" data-section="{section_id}">\n'
            f'        <div class="section-header">\n'
            f'          <h2 class="section-title">{title}</h2>\n'
            f'          <button class="collapse-button" type="button" aria-expanded="true" '
            f'aria-controls="{section_id}-body" aria-label="Collapse {label}"></button>\n'
            f'        </div>\n'
            f'        <div class="section-body slot-content" id="{section_id}-body">{markdown_to_html(body)}</div>\n'
            f'      </section>\n'
        )
    return "\n".join(nav), "\n".join(bodies)


def render_html(markdown: str, template: str, generated_at: str | None = None) -> str:
    title, summary, sections = parse_manual(markdown)
    generated_at = generated_at or datetime.now(timezone.utc).isoformat()
    project_name = project_name_from_title(title)

    rendered_sections: dict[str, str] = {}
    present_section_ids: set[str] = set()
    for heading, (slot, section_id) in SECTION_SLOTS.items():
        if heading in sections and sections[heading].strip():
            rendered_sections[slot] = markdown_to_html(sections[heading])
            present_section_ids.add(section_id)

    output = template
    scalar_slots = {
        "manual_title": html.escape(title),
        "project_name": html.escape(project_name),
        "manual_summary": html.escape(summary),
        "generated_at": html.escape(generated_at),
    }
    for slot, value in scalar_slots.items():
        output = replace_slot(output, slot, value)

    other_nav, other_html = render_other_sections(sections)
    output = replace_slot(output, "other_sections_nav", other_nav)
    output = replace_slot(output, "other_sections_html", other_html)

    slots_by_id = {section_id: slot for slot, section_id in SECTION_SLOTS.values()}
    for section_id, slot in slots_by_id.items():
        if section_id in present_section_ids:
            output = replace_slot(output, slot, rendered_sections[slot])
        else:
            output = replace_slot(output, slot, "")
            output = remove_section_and_nav(output, section_id)

    output = re.sub(r"<!--[\s\S]*?-->", "", output)
    output = re.sub(r"\{\{[a-zA-Z0-9_]+\}\}", "", output)
    return output


def render_file(
    how_it_works_path: str | Path,
    template_path: str | Path | None = None,
    output_path: str | Path | None = None,
) -> Path:
    source = Path(how_it_works_path)
    template = Path(template_path) if template_path else Path(__file__).with_name("manual-template.html")
    output = Path(output_path) if output_path else source.parent / "USER-MANUAL.html"

    html_text = render_html(
        source.read_text(encoding="utf-8"),
        template.read_text(encoding="utf-8"),
    )
    output.write_text(html_text, encoding="utf-8")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Render HOW_IT_WORKS.md to USER-MANUAL.html")
    parser.add_argument("how_it_works", nargs="?", default="HOW_IT_WORKS.md")
    parser.add_argument("--template", default=str(Path(__file__).with_name("manual-template.html")))
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    output = render_file(args.how_it_works, args.template, args.output)
    print(f"Rendered {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
