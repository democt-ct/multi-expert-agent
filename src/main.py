from __future__ import annotations

import sys

import click


@click.command()
@click.option(
    "--model",
    default="gpt-4o-mini",
    show_default=True,
    help="OpenAI 模型名称",
)
def main(model: str) -> None:
    """企业多专家 Agent 系统 — CLI 入口

    输入自然语言问题，系统自动路由到对应的专家 Agent 回答。
    """
    click.echo(click.style("=" * 56, fg="blue"))
    click.echo(
        click.style(
            "  🏢  企业多专家 Agent 系统 v0.1",
            fg="cyan",
            bold=True,
        )
    )
    click.echo(click.style("=" * 56, fg="blue"))
    click.echo()
    click.echo("  orc: 配置模型为 " + model)
    click.echo("  输入 /help 查看帮助，/quit 退出")
    click.echo()

    _repl(model)


def _repl(model: str) -> None:
    """交互式 REPL 循环（骨架 — 第3周接入真实 Agent）"""
    history: list[dict] = []

    while True:
        try:
            query = click.prompt(
                click.style("你", fg="green", bold=True),
                prompt_suffix=" > ",
            )
        except (EOFError, KeyboardInterrupt):
            click.echo()
            break

        if not query.strip():
            continue

        if query.strip().lower() in ("/quit", "/exit", "/q"):
            break

        if query.strip().lower() == "/help":
            _show_help()
            continue

        if query.strip().lower() == "/clear":
            history.clear()
            click.echo(click.style("对话历史已清空。", fg="yellow"))
            continue

        # --- 骨架阶段：返回占位回答（第3周替换为真实 Agent 调用） ---
        click.echo()
        click.echo(
            click.style(
                "  🤖 [Orchestrator] 收到你的问题，正在路由到对应专家...",
                fg="cyan",
            )
        )
        click.echo(
            click.style(
                "  ⏳ （Agent 集成进行中 — 第3周完成后将返回真实回答）",
                fg="yellow",
            )
        )
        click.echo()

        history.append({"role": "user", "content": query})
        history.append(
            {
                "role": "assistant",
                "content": (
                    f"[骨架模式] 已收到你的问题：「{query}」。"
                    "Agent 系统正在集成中，请等待第3周更新。"
                ),
            }
        )

        click.echo(
            click.style(
                f"  🤖 系统: [骨架模式] 已收到你的问题：「{query}」。"
                "Agent 系统正在集成中，请等待第3周更新。",
                fg="white",
            )
        )
        click.echo()


def _show_help() -> None:
    """显示帮助信息"""
    help_text = f"""
{click.style("可用命令", fg="cyan", bold=True)}:
  /help, /h    显示此帮助
  /clear        清空对话历史
  /quit, /exit  退出系统

{click.style("使用说明", fg="cyan", bold=True)}:
  直接输入你的问题，系统会自动判断领域并路由到对应专家。

{click.style("支持的领域", fg="cyan", bold=True)}:
  🏥 HR 专家    — 人事制度、考勤、请假、薪酬福利
  💻 IT 专家    — 设备申领、报修、软件安装、密码
  ⚖️ 法务专家   — 合规、合同、数据保护
"""
    click.echo(help_text)


if __name__ == "__main__":
    sys.exit(main())
