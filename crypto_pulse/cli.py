"""Typer CLI Interface for Crypto Pulse 2026."""

import asyncio
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from crypto_pulse.bot import CryptoPulseBot
from crypto_pulse.backtest.engine import BacktestEngine
from crypto_pulse.strategies.rsi_strategy import RSIStrategy
from crypto_pulse.strategies.macd_strategy import MACDStrategy
from crypto_pulse.strategies.ensemble import EnsembleStrategy
from crypto_pulse.context.skill_memory import SkillMemoryManager

app = typer.Typer(
    name="crypto-pulse",
    help="Crypto Pulse 2026: Sovereign Agentic AI Trading Engine CLI",
    add_completion=False,
)
console = Console()


@app.command()
def run(
    mode: str = typer.Option("paper", "--mode", "-m", help="paper or live"),
    symbol: str = typer.Option("BTCUSDT", "--symbol", "-s", help="Target symbol"),
    continuous: int = typer.Option(1, "--continuous", "-c", help="Iterations (0 = single)"),
):
    """Runs the 5-node autonomous agentic swarm."""
    console.print(Panel.fit(
        "[bold green]Crypto Pulse 2026 Sovereign Swarm[/bold green]\n"
        f"Mode: [yellow]{mode.upper()}[/yellow] | Target: [cyan]{symbol}[/cyan]",
        title="Agentic AI Trading Engine"))

    async def _run():
        bot = CryptoPulseBot(mode=mode, symbol=symbol)
        if continuous > 1:
            results = await bot.run_continuous(iterations=continuous)
            result = results[-1] if results else {}
        else:
            result = await bot.run_single_iteration()

        table = Table(title="Execution Summary", show_header=True, header_style="bold magenta")
        table.add_column("Property", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Execution Receipt", str(result.get("execution_receipt", "N/A")))
        table.add_row("Symbol", str(result.get("selected_pair", result.get("symbol", "N/A"))))
        table.add_row("Market Regime", str(result.get("market_regime", "N/A")))
        table.add_row("Completed", str(result.get("is_complete", False)))

        hv = result.get("harness", {})
        sc = hv.step_count if hasattr(hv, "step_count") else hv.get("step_count", 0) if isinstance(hv, dict) else 0
        tc = hv.total_tokens_used if hasattr(hv, "total_tokens_used") else hv.get("total_tokens_used", 0) if isinstance(hv, dict) else 0
        cs = hv.cost_accumulator_usd if hasattr(hv, "cost_accumulator_usd") else hv.get("cost_accumulator_usd", 0.0) if isinstance(hv, dict) else 0.0

        table.add_row("Steps Executed", str(sc))
        table.add_row("Tokens Consumed", str(tc))
        table.add_row("Cost Accumulator", f"${cs:.4f}")

        if result.get("multi_pair_results"):
            table.add_row("Pairs Scanned", str(len(result["multi_pair_results"])))
        if result.get("binance_order_id"):
            table.add_row("Order ID", result["binance_order_id"])
        if result.get("x402_receipt"):
            table.add_row("x402 Payment", result["x402_receipt"])

        console.print(table)

    asyncio.run(_run())


@app.command()
def backtest(
    symbol: str = typer.Option("BTCUSDT", "--symbol", "-s", help="Target symbol"),
    strategy: str = typer.Option("ensemble", "--strategy", "-st", help="rsi, macd, ensemble"),
    days: int = typer.Option(30, "--days", "-d", help="Backtest window"),
    capital: float = typer.Option(10000.0, "--capital", "-c", help="Initial capital USD"),
):
    """Runs historical strategy backtest."""
    console.print(f"[bold cyan]Backtest: '{symbol}' ({strategy}) over {days} days...[/bold cyan]")

    strat_map = {"rsi": RSIStrategy(), "macd": MACDStrategy(), "ensemble": EnsembleStrategy()}
    sel = strat_map.get(strategy.lower(), EnsembleStrategy())
    engine = BacktestEngine(initial_capital_usd=capital)
    df = engine.generate_synthetic_ohlcv(days=days)
    results = engine.run_backtest(sel, df)


    table = Table(title=f"Backtest Report", show_header=True, header_style="bold blue")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="bold green")
    table.add_row("Strategy", results["strategy_name"])
    table.add_row("Initial Capital", f"${results['initial_capital_usd']:,.2f}")
    table.add_row("Final Value", f"${results['final_portfolio_value_usd']:,.2f}")
    table.add_row("Total Return", f"{results['total_return_pct']}%")
    table.add_row("Sharpe Ratio", str(results["sharpe_ratio"]))
    table.add_row("Max Drawdown", f"{results['max_drawdown_pct']}%")
    table.add_row("Total Trades", str(results["total_trades"]))
    table.add_row("Win Rate", f"{results['win_rate_pct']}%")
    console.print(table)


@app.command()
def memory():
    """Inspects dynamic SKILL.md memory context."""
    mgr = SkillMemoryManager()
    content = mgr.read_skill_context()
    console.print(Panel(content, title="[bold green]Dynamic SKILL.md Context[/bold green]"))


@app.command()
def scan():
    """Runs multi-pair scan with current Regime + CoinGecko data."""
    async def _scan():
        from crypto_pulse.mcp.regime_server import RegimeMCPServer
        from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
        from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
        from crypto_pulse.config.settings import settings

        r = RegimeMCPServer(api_key=settings.regime_api_key)
        cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
        cl = BinanceFuturesMCPServer()

        regime = await r.fetch_regime()
        summary = regime.get("signal_summary", {})
        dur = regime.get("regime_duration_hours", 0.0)
        dur_str = f"{dur:.1f}h" if dur > 0 else "N/A"
        sig_str = f"Signals: [green]{summary.get('bullish', 0)} bull[/green] / [red]{summary.get('bearish', 0)} bear[/red] / [dim]{summary.get('neutral', 0)} neutral[/dim]" if summary else ""

        panel_text = (
            f"[bold]Regime: {regime.get('regime', 'unknown').upper()}[/bold]\n"
            f"Confidence: {regime.get('confidence', 0)}%\n"
            f"Action: {regime.get('action', 'neutral')}\n"
            f"Duration: {dur_str}"
        )
        if sig_str:
            panel_text += f"\n{sig_str}"

        console.print(Panel(panel_text, title="Market Regime (GetRegime.com)"))


        oi = await cl.fetch_open_interest("BTC")
        console.print(f"BTC Open Interest: ${oi.get('open_interest_usd', 0):,.0f}")

        for coin in ["bitcoin", "ethereum", "solana"]:
            snap = await cg.fetch_market_snapshot(coin)
            p = snap.get("price_usd", 0)
            t = snap.get("trend", "N/A")
            v = snap.get("24h_volume", 0)
            console.print(f"  {coin.upper():12s} ${p:>8,.2f}  {t:10s}  Vol: ${v:,.0f}")

    asyncio.run(_scan())


@app.command()
def arbitrage(
    capital: float = typer.Option(50.0, "--capital", "-c", help="Capital per leg in USD"),
    min_profit: float = typer.Option(0.3, "--min-profit", "-p", help="Minimum profit % to execute"),
    interval: float = typer.Option(0.5, "--interval", "-i", help="Scan interval in seconds"),
    continuous: bool = typer.Option(False, "--continuous", help="Run in continuous loop"),
    mode: str = typer.Option("paper", "--mode", "-m", help="paper or live"),
):
    """Scans for triangular arbitrage opportunities on Binance Spot."""
    from crypto_pulse.strategies.triangular_arbitrage import TriangularArbitrageScanner, DEFAULT_TRIPLETS
    from typing import Dict

    console.print(Panel.fit(
        "[bold yellow]Triangular Arbitrage Scanner[/bold yellow]\n"
        f"Capital: [cyan]${capital:.2f}[/cyan] | Min Profit: [green]{min_profit}%[/green] | "
        f"Mode: [magenta]{mode.upper()}[/magenta]",
        title="Stat Arb Engine",
    ))

    scanner = TriangularArbitrageScanner(
        starting_capital_usd=capital,
        min_net_profit_pct=min_profit / 100.0,
    )

    async def _fetch_prices() -> Dict[str, Dict[str, float]]:
        import httpx
        prices = {}
        unique_pairs = set()
        for t in DEFAULT_TRIPLETS:
            unique_pairs.update(t)
        async with httpx.AsyncClient(timeout=10) as client:
            for pair in unique_pairs:
                try:
                    resp = await client.get(
                        f"https://api.binance.com/api/v3/ticker/bookTicker?symbol={pair}"
                    )
                    data = resp.json()
                    prices[pair] = {
                        "ask": float(data.get("askPrice", 0)),
                        "bid": float(data.get("bidPrice", 0)),
                    }
                except Exception as e:
                    console.print(f"[red]Failed to fetch {pair}: {e}[/red]")
        return prices

    async def _run():
        if continuous:
            import asyncio as _asyncio
            while True:
                prices = await _fetch_prices()
                opps = scanner.scan_all_triplets(prices)
                if opps:
                    for opp in opps:
                        console.print(f"[green]OPP[/green] {opp['triplet']} yield={opp['profit_pct']}%")
                else:
                    console.print("[dim]No opportunities this scan.[/dim]", end="\r")
                await _asyncio.sleep(interval)
        else:
            prices = await _fetch_prices()
            opps = scanner.scan_all_triplets(prices, capital_usd=capital)
            if not opps:
                console.print("[dim]No arbitrage opportunities found.[/dim]")
                return

            table = Table(title="Arbitrage Opportunities", show_header=True, header_style="bold green")
            table.add_column("Triangle", style="cyan")
            table.add_column("Profit %", style="yellow")
            table.add_column("Profit USD", style="green")
            table.add_column("Leg 1 Price", style="white")
            table.add_column("Leg 2 Price", style="white")
            table.add_column("Leg 3 Price", style="white")

            for opp in opps:
                table.add_row(
                    " → ".join(opp["triplet"]),
                    f"{opp['profit_pct']}%",
                    f"${opp['expected_yield_usd']}",
                    f"${opp['leg1_price']}",
                    f"${opp['leg2_price']}",
                    f"${opp['leg3_price']}",
                )
            console.print(table)

    asyncio.run(_run())


@app.command()
def webhook(
    host: str = typer.Option("0.0.0.0", "--host", help="Webhook server host"),
    port: int = typer.Option(8010, "--port", "-p", help="Webhook server port"),
):
    """Starts the Regime webhook receiver server."""
    from crypto_pulse.webhooks.regime_webhook import run_webhook_server
    console.print(f"[bold cyan]Starting Regime Webhook server on {host}:{port}...[/bold cyan]")
    asyncio.run(run_webhook_server(host=host, port=port))


if __name__ == "__main__":
    app()
