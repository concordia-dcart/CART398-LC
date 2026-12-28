#!/usr/bin/env python3
"""Build a multi-branch GitHub Pages site from main and archive branches."""

from __future__ import annotations

import argparse
import html
import io
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import markdown

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en-US">
  <head>
    <meta charset="UTF-8">
    <meta http-equiv="X-UA-Compatible" content="IE=edge">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <style>
      :root {{
        color-scheme: light;
      }}
      * {{
        box-sizing: border-box;
      }}
      body {{
        margin: 0;
        background-color: #ffffff;
        color: #1f2328;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif;
        font-size: 16px;
        line-height: 1.5;
      }}
      .container-lg {{
        max-width: 1012px;
        margin-right: auto;
        margin-left: auto;
        padding: 32px 16px;
      }}
      @media (min-width: 768px) {{
        .container-lg {{
          padding: 32px 24px;
        }}
      }}
      .markdown-body > *:first-child {{
        margin-top: 0 !important;
      }}
      .markdown-body > *:last-child {{
        margin-bottom: 0 !important;
      }}
      .markdown-body h1,
      .markdown-body h2,
      .markdown-body h3,
      .markdown-body h4,
      .markdown-body h5,
      .markdown-body h6 {{
        margin-top: 24px;
        margin-bottom: 16px;
        font-weight: 600;
        line-height: 1.25;
      }}
      .markdown-body h1 {{
        padding-bottom: 0.3em;
        font-size: 2em;
        border-bottom: 1px solid #d1d9e0b3;
      }}
      .markdown-body h2 {{
        padding-bottom: 0.3em;
        font-size: 1.5em;
        border-bottom: 1px solid #d1d9e0b3;
      }}
      .markdown-body h3 {{
        font-size: 1.25em;
      }}
      .markdown-body p,
      .markdown-body ul,
      .markdown-body ol,
      .markdown-body pre,
      .markdown-body blockquote {{
        margin-top: 0;
        margin-bottom: 16px;
      }}
      .markdown-body ul,
      .markdown-body ol {{
        padding-left: 2em;
      }}
      .markdown-body li + li {{
        margin-top: 0.25em;
      }}
      .markdown-body a {{
        color: #0969da;
        text-decoration: none;
      }}
      .markdown-body a:hover {{
        text-decoration: underline;
      }}
      .markdown-body code {{
        padding: 0.2em 0.4em;
        font-size: 85%;
        background-color: #818b981f;
        border-radius: 6px;
        font-family: ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, monospace;
      }}
      .markdown-body pre {{
        padding: 16px;
        overflow: auto;
        font-size: 85%;
        line-height: 1.45;
        background-color: #f6f8fa;
        border-radius: 6px;
      }}
      .markdown-body pre code {{
        padding: 0;
        background-color: transparent;
      }}
      .markdown-body blockquote {{
        margin-left: 0;
        padding: 0 1em;
        color: #59636e;
        border-left: 0.25em solid #d1d9e0;
      }}
      .markdown-body hr {{
        height: 0.25em;
        padding: 0;
        margin: 24px 0;
        background-color: #d1d9e0;
        border: 0;
      }}
    </style>{head}
  </head>
  <body>
    <div class="container-lg px-3 my-5 markdown-body">
{body}
    </div>
  </body>
</html>
"""


# Animated background, only on the current edition (not the archives).
HYDRA_BACKGROUND = '\n    <script src="slides/hydra-bg.js" defer></script>'


def parse_branches(raw: str) -> list[str]:
    return [part for part in re.split(r"[\s,]+", raw.strip()) if part]


def extract_title(md_text: str, default: str = "CART398-LC") -> str:
    match = re.search(r"^#\s+(.+)$", md_text, flags=re.MULTILINE)
    if not match:
        return default
    return match.group(1).strip()


def render_markdown_page(md_text: str, head: str = "") -> str:
    title = html.escape(extract_title(md_text))
    body = markdown.markdown(md_text, extensions=["extra", "sane_lists"])
    return PAGE_TEMPLATE.format(title=title, body=body, head=head)


def resolve_git_ref(branch: str) -> str:
    for candidate in (f"origin/{branch}", branch):
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", candidate],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode == 0:
            return candidate
    raise RuntimeError(f"Could not resolve git ref for archive branch: {branch}")


def read_git_file(ref: str, path: str) -> str:
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def extract_git_slides(ref: str, destination: Path) -> None:
    result = subprocess.run(
        ["git", "archive", "--format=tar", ref, "slides"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        if sys.version_info >= (3, 12):
            archive.extractall(path=destination, filter="data")
        else:
            archive.extractall(path=destination)


def build_site(output_dir: Path, archives: list[str]) -> None:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / ".nojekyll").write_text("", encoding="utf-8")

    # Root edition from the current working tree (main).
    shutil.copytree(Path("slides"), output_dir / "slides")
    root_readme = Path("README.md").read_text(encoding="utf-8")
    (output_dir / "index.html").write_text(
        render_markdown_page(root_readme, head=HYDRA_BACKGROUND),
        encoding="utf-8",
    )
    built = ["/"]

    # Archived editions extracted directly from git branches.
    for branch in archives:
        ref = resolve_git_ref(branch)
        target_dir = output_dir / branch
        target_dir.mkdir(parents=True, exist_ok=True)
        archive_readme = read_git_file(ref, "README.md")
        (target_dir / "index.html").write_text(
            render_markdown_page(archive_readme),
            encoding="utf-8",
        )
        extract_git_slides(ref, target_dir)
        built.append(f"/{branch}/ (from {ref})")

    print(f"Built site in {output_dir}:")
    for entry in built:
        print(f"  - {entry}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default="_site",
        help="Output directory for the assembled site (default: _site)",
    )
    parser.add_argument(
        "--archives",
        default="",
        help="Whitespace- or comma-separated list of archive branch names",
    )
    args = parser.parse_args()
    build_site(Path(args.output), parse_branches(args.archives))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
