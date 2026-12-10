"""Build the submission PDF using local Pandoc and headless Microsoft Edge."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "2026autumn_ECNU_PJ2_10245501467_师旭辉.md"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPORT.with_suffix(".pdf"))
    args = parser.parse_args()
    pandoc = shutil.which("pandoc")
    edge = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    if not pandoc or not edge.is_file():
        raise SystemExit("PDF build requires Pandoc and Microsoft Edge installed locally.")
    output = args.output.resolve()
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with tempfile.TemporaryDirectory(prefix="douban_report_", ignore_cleanup_errors=True) as folder:
        temporary = Path(folder)
        html = temporary / "report.html"
        generated_pdf = temporary / "report.pdf"
        stylesheet = (ROOT / "reports/report.css").as_uri()
        subprocess.run([
            pandoc, str(REPORT), "--standalone", "--metadata=lang:zh-CN",
            "--metadata=pagetitle:新豆瓣系统开发报告", "--css", stylesheet,
            "--output", str(html),
        ], check=True, timeout=30, creationflags=flags)
        subprocess.run([
            str(edge), "--headless", "--disable-gpu", "--disable-extensions",
            "--disable-background-networking", "--no-first-run", "--no-pdf-header-footer",
            f"--user-data-dir={temporary / 'profile'}", f"--print-to-pdf={generated_pdf}", html.as_uri(),
        ], check=True, timeout=45, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
        if not generated_pdf.is_file() or generated_pdf.stat().st_size < 1000:
            raise SystemExit("PDF was not generated correctly.")
        shutil.copy2(generated_pdf, output)
    print(f"PDF generated: {output}")


if __name__ == "__main__":
    main()
