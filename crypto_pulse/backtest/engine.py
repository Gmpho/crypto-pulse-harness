"""Historical Backtesting Engine with Performance Metrics."""

import logging
from typing import Dict, Any, List
import pandas as pd
import numpy as np
from crypto_pulse.strategies.base import BaseStrategy


class BacktestEngine:
    """Historical strategy backtesting simulator with performance metrics."""

    def __init__(self, initial_capital_usd: float = 10000.0, fee_pct: float = 0.001):
        self.initial_capital = initial_capital_usd
        self.fee_pct = fee_pct

    def generate_synthetic_ohlcv(self, days: int = 30, base_price: float = 94250.0) -> pd.DataFrame:
        """Generates realistic synthetic OHLCV data for backtesting."""
        np.random.seed(42)
        dates = pd.date_range(end=pd.Timestamp.now(), periods=days * 24, freq="1h")
        
        returns = np.random.normal(0.0002, 0.008, len(dates))
        price_series = base_price * np.exp(np.cumsum(returns))
        
        df = pd.DataFrame({
            "timestamp": dates,
            "open": price_series * (1 + np.random.normal(0, 0.001, len(dates))),
            "high": price_series * (1 + abs(np.random.normal(0, 0.003, len(dates)))),
            "low": price_series * (1 - abs(np.random.normal(0, 0.003, len(dates)))),
            "close": price_series,
            "volume": np.random.uniform(100, 5000, len(dates)) * price_series,
        })
        return df

    def market_prices_to_ohlcv(self, prices: List) -> pd.DataFrame:
        """Builds an OHLCV DataFrame from a CoinGecko market_chart prices list.

        prices: list of [timestamp_ms, price] pairs.
        Only closes are available from CoinGecko; open/high/low are derived
        approximations so downstream strategies and metrics work unchanged.
        """
        if not prices:
            raise ValueError(
                "No real market prices available; refusing to synthesize OHLCV "
                "for a market-data backtest"
            )

        closes = pd.Series([float(p[1]) for p in prices])
        timestamps = [p[0] for p in prices]
        return pd.DataFrame({
            "timestamp": pd.to_datetime(timestamps, unit="ms"),
            "open": closes,
            "high": closes * 1.001,
            "low": closes * 0.999,
            "close": closes,
            "volume": 0.0,
        })

    def run_backtest(self, strategy: BaseStrategy, df: pd.DataFrame) -> Dict[str, Any]:
        """Runs backtest of strategy over OHLCV dataset."""
        cash = self.initial_capital
        asset_qty = 0.0
        trades: List[Dict[str, Any]] = []
        portfolio_values: List[float] = []
        portfolio_timestamps: List[str] = []

        window_size = 30
        for i in range(window_size, len(df)):
            sub_df = df.iloc[:i]
            current_close = float(sub_df["close"].iloc[-1])
            timestamp = sub_df["timestamp"].iloc[-1]

            signal, confidence, meta = strategy.evaluate(sub_df)

            # Execution Logic — allow small accounts (e.g. $2.77) to trade
            trade_usd = min(cash * 0.2, 500.0)
            if signal == "BUY" and cash > trade_usd:
                fee = trade_usd * self.fee_pct
                qty_bought = (trade_usd - fee) / current_close
                asset_qty += qty_bought
                cash -= trade_usd
                trades.append({
                    "timestamp": str(timestamp),
                    "type": "BUY",
                    "price": current_close,
                    "qty": qty_bought,
                    "value_usd": trade_usd,
                })

            elif signal == "SELL" and asset_qty > 0.0001:
                sell_usd = asset_qty * current_close
                fee = sell_usd * self.fee_pct
                net_usd = sell_usd - fee
                cash += net_usd
                trades.append({
                    "timestamp": str(timestamp),
                    "type": "SELL",
                    "price": current_close,
                    "qty": asset_qty,
                    "value_usd": net_usd,
                })
                asset_qty = 0.0

            total_val = cash + (asset_qty * current_close)
            portfolio_values.append(total_val)
            portfolio_timestamps.append(str(timestamp))

        # Performance Metrics Calculation
        final_value = cash + (asset_qty * float(df["close"].iloc[-1]))
        total_return_pct = ((final_value - self.initial_capital) / self.initial_capital) * 100.0

        p_series = pd.Series(portfolio_values)
        daily_returns = p_series.pct_change().dropna()
        
        sharpe_ratio = 0.0
        if daily_returns.std() > 0:
            sharpe_ratio = float((daily_returns.mean() / daily_returns.std()) * np.sqrt(24 * 365))

        cum_max = p_series.cummax()
        drawdown = (p_series - cum_max) / cum_max
        max_drawdown_pct = float(abs(drawdown.min()) * 100.0) if not drawdown.empty else 0.0

        equity_curve = [
            {"timestamp": ts, "value": round(float(val), 2)}
            for ts, val in zip(portfolio_timestamps, portfolio_values)
        ]
        drawdown_curve = [
            {"timestamp": ts, "drawdown_pct": round(float(dd) * 100.0, 3)}
            for ts, dd in zip(portfolio_timestamps, drawdown)
        ]

        win_trades = 0
        buy_price = 0.0
        for t in trades:
            if t["type"] == "BUY":
                buy_price = t["price"]
            elif t["type"] == "SELL" and buy_price > 0:
                if t["price"] > buy_price:
                    win_trades += 1

        total_completed_trades = len([t for t in trades if t["type"] == "SELL"])
        win_rate_pct = (win_trades / total_completed_trades * 100.0) if total_completed_trades > 0 else 0.0

        return {
            "strategy_name": strategy.name,
            "initial_capital_usd": self.initial_capital,
            "final_portfolio_value_usd": round(final_value, 2),
            "total_return_pct": round(total_return_pct, 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "total_trades": len(trades),
            "win_rate_pct": round(win_rate_pct, 1),
            "trades_sample": trades[:5],
            "equity_curve": equity_curve,
            "drawdown_curve": drawdown_curve,
        }
