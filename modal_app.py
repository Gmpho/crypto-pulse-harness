"""Modal.com Serverless Cloud Deployment Module for Crypto Pulse 2026."""

import asyncio
from crypto_pulse.bot import CryptoPulseBot

# Modal stub definition for serverless deployment
try:
    import modal

    app = modal.App("crypto-pulse-2026")
    image = modal.Image.debian_slim().pip_install_from_pyproject("pyproject.toml")

    @app.function(image=image, schedule=modal.Cron("*/15 * * * *"))  # Run every 15 minutes
    async def scheduled_swarm_run():
        """Scheduled serverless execution job on Modal."""
        bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
        res = await bot.run_single_iteration()
        print(f"[MODAL CRON EXECUTION] Receipt: {res.get('execution_receipt')}")
        return res

except ImportError:
    # If modal is not installed locally, provide standard wrapper function
    async def scheduled_swarm_run():
        bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
        return await bot.run_single_iteration()


if __name__ == "__main__":
    asyncio.run(scheduled_swarm_run())
