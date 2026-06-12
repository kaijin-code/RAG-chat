import sys
from pathlib import Path

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.pipeline import RAGPipeline

console = Console()


@click.group()
@click.pass_context
def cli(ctx):
    """RAG 知识库助手 - 文档解析、向量化存储与智能问答"""
    ctx.ensure_object(dict)
    ctx.obj["pipeline"] = RAGPipeline()


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.pass_context
def ingest(ctx, path):
    """导入文档或目录到知识库"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]

    console.print(f"\n[bold blue]正在扫描:[/bold blue] {path}")
    result = pipeline.ingest(path)

    console.print(f"\n[bold green]导入完成![/bold green]")
    console.print(f"  文件数: {result.files}")
    console.print(f"  文本块: {result.chunks}")
    if result.errors:
        console.print(f"\n[bold yellow]警告 ({len(result.errors)}):[/bold yellow]")
        for err in result.errors:
            console.print(f"  - {err}")


@cli.command()
@click.argument("question")
@click.pass_context
def query(ctx, question):
    """单次查询知识库"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]

    console.print(f"\n[bold]问题:[/bold] {question}\n")

    with console.status("[bold blue]检索并生成回答中...[/bold blue]"):
        response = pipeline.query(question)

    console.print(Panel(Markdown(response.answer), title="回答", border_style="green"))

    if response.sources:
        console.print("\n[bold]引用来源:[/bold]")
        for i, src in enumerate(response.sources, 1):
            source_name = Path(src.source).name
            detail = source_name
            if src.page_number:
                detail += f" (第{src.page_number}页)"
            if src.section_header:
                detail += f" [{src.section_header}]"
            console.print(f"  [{i}] {detail} - 相似度: {src.score:.2f}")
    console.print()


@cli.command()
@click.pass_context
def chat(ctx):
    """交互式对话模式"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]

    stats = pipeline.get_stats()
    console.print(f"\n[bold blue]RAG 知识库助手[/bold blue] (输入 quit 退出)")
    console.print(f"已加载 {stats['total_documents']} 个文档, {stats['total_chunks']} 个文本块\n")

    while True:
        try:
            question = console.input("[bold green]您:[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n再见!")
            break

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q", "退出"):
            console.print("再见!")
            break

        with console.status("[bold blue]思考中...[/bold blue]"):
            response = pipeline.query(question)

        console.print()
        console.print(Panel(Markdown(response.answer), title="回答", border_style="green"))

        if response.sources:
            console.print("\n[bold dim]引用来源:[/bold dim]")
            for i, src in enumerate(response.sources, 1):
                source_name = Path(src.source).name
                detail = source_name
                if src.page_number:
                    detail += f" (第{src.page_number}页)"
                if src.section_header:
                    detail += f" [{src.section_header}]"
                console.print(f"  [dim][{i}] {detail} - {src.score:.2f}[/dim]")
        console.print()


@cli.command("list")
@click.pass_context
def list_docs(ctx):
    """列出已索引的文档"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]
    docs = pipeline.list_documents()

    if not docs:
        console.print("\n[yellow]知识库为空，请先使用 ingest 命令导入文档[/yellow]\n")
        return

    table = Table(title="已索引文档")
    table.add_column("文件", style="cyan")
    table.add_column("类型", style="magenta")
    table.add_column("文本块数", justify="right", style="green")

    for doc in docs:
        table.add_row(
            Path(doc["source"]).name,
            doc["doc_type"].upper(),
            str(doc["chunks"]),
        )

    console.print(table)


@cli.command()
@click.argument("source")
@click.confirmation_option(prompt="确定要删除该文档吗？")
@click.pass_context
def delete(ctx, source):
    """从知识库中删除指定文档"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]
    pipeline.delete_document(source)
    console.print(f"[green]已删除: {source}[/green]")


@cli.command()
@click.pass_context
def stats(ctx):
    """查看知识库统计信息"""
    pipeline: RAGPipeline = ctx.obj["pipeline"]
    info = pipeline.get_stats()

    table = Table(title="知识库统计")
    table.add_column("项目", style="cyan")
    table.add_column("值", style="green")

    table.add_row("文档总数", str(info["total_documents"]))
    table.add_row("文本块总数", str(info["total_chunks"]))
    table.add_row("Collection", info["collection"])
    table.add_row("存储路径", info["persist_dir"])

    console.print(table)


if __name__ == "__main__":
    cli()
