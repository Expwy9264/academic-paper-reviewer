"""Locate pages to inspect. Never evaluates scholarly or editorial quality."""
import argparse
import re
from pathlib import Path

def pages(path):
    if path.suffix.lower()==".pdf":
        try:
            import pymupdf as pdf
        except ImportError:
            raise ValueError("PDF 需要 PyMuPDF，也可使用带换页符的 UTF-8 文本") from None
        with pdf.open(str(path)) as doc:
            return [page.get_text("text") for page in doc]
    if path.suffix.lower() not in (".md",".txt",".tex"):
        raise ValueError("请使用 PDF、TXT、MD 或 TEX")
    return path.read_text(encoding="utf-8-sig").rstrip("\f\r\n").split("\f")

REF=r"(?i)(?:\b(?:section|lemma|theorem|corollary|proposition|definition|figure|table|appendix|eq\.|fig\.)\s*[\dA-Z]|\b(?:see|cf\.)\s+\(|\u00a7\s*\d|\\(?:eqref|ref|cref|autoref)\{|(?:定理|引理|推论|定义|第)\s*\d)"
CAVEAT=r"(?i)\b(?:does not|do not|not claim|no guarantee|we stress|we emphasize|it is important to note|should not be interpreted)\b|并不意味着|不主张|需要强调|不声称"
SKIP=r"```.*?```|`[^`\n]*`|\\begin\{(equation\*?|align\*?|verbatim|lstlisting)\}.*?\\end\{\1\}|\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)|\$[^$\n]+\$|https?://\S+"

def inspect(page):
    prose=re.sub(SKIP," ",page,flags=re.S)
    lines=[line.strip() for line in prose.splitlines() if line.strip()]
    symbols=len(re.findall(r"[≤≥∀∃∑∏∈⊆≠→⇒∞∼≈±=<>]|\\(?:frac|sum|Theta|mathbb)\b",page))
    sentences=re.split(r"(?<=[.!?。！？])\s+|(?<=[。！？])",re.sub(r"\s+"," ",prose))
    def length(s):
        return len(re.findall(r"[A-Za-z]+(?:['-][A-Za-z]+)*|[\u4e00-\u9fff]",s))
    longest=max(sentences,key=length,default="")
    return dict(lines=len(lines),references=len(re.findall(REF,prose)),
                symbols=symbols,caveats=len(re.findall(CAVEAT,prose)),
                longest=length(longest),sample=longest[:100])

def report(path):
    source=pages(path)
    if not source or not any(page.strip() for page in source):
        raise ValueError("无可抽取文字，请直接查看渲染页")
    notes=[inspect(t) for t in source]
    body=[i for i,t in enumerate(source) if i and t.strip() and not re.match(
        r"(?i)^\s*(?:references|bibliography|参考文献)\b",t)] or [0]
    print("仅用于抽样。单位为文件页序，英文按词、汉字按字。符号和提取误差均需看原页。")
    print("首页",notes[0]["sample"])
    for key,label in (("references","交叉引用"),("symbols","符号"),("lines","非空行"),
                      ("longest","长句线索"),("caveats","重复限定线索")):
        index=max(body,key=lambda i:notes[i][key])
        amount=notes[index][key]
        if amount:
            print(f"{label}　文件第 {index+1} 页　{amount}",notes[index]["sample"] if key=="longest" else "")
    print("核实页码，排除目录、参考文献等非主体内容。逐页读原文和图像，再决定是否需要修改。")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    try:
        report(parser.parse_args().file)
    except (OSError,ValueError,RuntimeError) as exc:
        raise SystemExit(str(exc))
