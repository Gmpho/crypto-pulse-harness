"""Configuration module for Crypto Pulse 2026."""

import os
from typing import Literal, Optional
from pydantic import Field, ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mode: Literal["paper", "live", "backtest"] = Field(
        default="paper", description="Execution mode"
    )
    default_symbol: str = Field(default="BTCUSDT", description="Default trading pair")
    max_trade_allocation_usd: float = Field(
        default=200.0, description="Hard cap on trade size in USD"
    )
    max_slippage: float = Field(
        default=0.005, description="Maximum allowable slippage (0.5%)"
    )
    max_swarm_steps: int = Field(
        default=5, description="Maximum loop iterations before forced halt"
    )

    # MCP Endpoints
    coingecko_mcp_url: str = Field(
        default="http://localhost:8001", description="CoinGecko MCP server URL"
    )
    binance_mcp_url: str = Field(
        default="http://localhost:8002", description="Binance MCP server URL"
    )
    regime_mcp_url: str = Field(
        default="http://localhost:8004", description="Regime API MCP server URL"
    )

    # API Keys
    binance_api_key: str = Field(default="", description="Binance API Key")
    binance_secret_key: str = Field(default="", description="Binance Secret Key")
    coingecko_api_key: str = Field(default="", description="CoinGecko API Key")
    regime_api_key: str = Field(default="", description="Regime API Key")

    # LLM Provider Keys
    groq_api_key: str = Field(default="", description="Groq API Key")
    groq_model: str = Field(default="openai/gpt-oss-120b", description="Groq chat model")
    groq_vision_model: str = Field(
        default="qwen/qwen3.8-27b", description="Groq vision model for chart/image analysis"
    )
    ollama_base_url: str = Field(default="http://localhost:11434", description="Ollama base URL")
    ollama_model: str = Field(default="qwen2.5:1.5b", description="Ollama local model")
    openrouter_api_key: str = Field(default="", description="OpenRouter API Key")
    openai_api_key: str = Field(default="", description="OpenAI API Key")
    anthropic_api_key: str = Field(default="", description="Anthropic API Key")
    preferred_llm_provider: str = Field(default="auto", description="Preferred LLM provider")
    llm_primary_model: str = Field(default="gpt-4o", description="Primary LLM model")
    llm_fallback_model: str = Field(
        default="claude-sonnet-4-20250514", description="Fallback LLM model"
    )

    # Coinbase x402 Protocol / Agentic Wallet
    x402_enabled: bool = Field(default=False, description="Enable Coinbase x402 payments (off by default; never auto-pays without a real 402 challenge)")
    cdp_api_key_id: str = Field(default="", description="CDP API Key ID")
    cdp_api_key_secret: str = Field(default="", description="CDP API Key Secret")
    cdp_wallet_secret: str = Field(default="", description="CDP Wallet Secret")
    cdp_network_id: str = Field(
        default="base-sepolia", description="Network for Agentic Wallet"
    )
    x402_agentic_wallet_address: str = Field(
        default="", description="Agentic wallet address on Base"
    )
    x402_max_payment_usdc: float = Field(
        default=0.1, description="Max USDC per x402 micropayment"
    )

    # WebSocket Streaming
    websocket_enabled: bool = Field(default=False, description="Enable WebSocket streaming")
    websocket_pairs: str = Field(
        default="btcusdt,ethusdt,solusdt", description="Comma-separated WebSocket pairs"
    )

    # Multi-Pair Scanning
    multi_pair_scan: bool = Field(default=True, description="Enable top-10 coin scanning")
    top_n_pairs: int = Field(default=10, description="Number of top coins to scan")

    # Bring Your Own Keys (BYOK) & Multi-Tenant Security
    vault_master_key: str = Field(default="", description="Master base64 AES key for BYOK key vault")
    vault_store_path: str = Field(
        default="vault_store.json",
        description="Path for the encrypted BYOK vault (written atomically, mode 0600)",
    )
    byok_enabled: bool = Field(default=True, description="Enable multi-tenant BYOK credentials")

    # BYOK vault / Hummingbot credential encryption
    hummingbot_password: str = Field(
        default="", description="Hummingbot CONFIG_PASSWORD used to encrypt connector secrets"
    )

    # Dynamic Universal Token Indexer
    token_index_ttl_seconds: int = Field(default=900, description="Token index cache TTL in seconds")
    dexscreener_search_enabled: bool = Field(default=True, description="Enable DexScreener search for 10,000+ coins")

    # Vector RAG Settings
    vector_rag_enabled: bool = Field(default=True, description="Enable low-latency Vector RAG for chat")
    max_rag_results: int = Field(default=3, description="Top-k RAG search results")

    # LangSmith Observability & Tracing
    langchain_tracing_v2: bool = Field(default=True, description="Enable LangSmith tracing & monitoring")
    langchain_api_key: str = Field(default="", description="LangSmith API Key")
    langchain_project: str = Field(default="crypto-pulse-2026", description="LangSmith project name")
    langchain_endpoint: str = Field(default="https://api.smith.langchain.com", description="LangSmith API endpoint")

    # API Secret Key (shared token for write-endpoint protection)
    api_secret_key: str = Field(default="", description="Shared API key for sensitive endpoint auth")

    # Identity minting. The demo frontend is single-user; ``app_user_id`` is the
    # only identity it may mint a token for. Deployments that add a real login
    # flow can override this. Comma-separated ``admin_user_ids`` are the only
    # identities allowed to receive role=admin (and therefore run live mode).
    app_user_id: str = Field(default="1", description="Application user id minted for browser sessions")
    admin_user_ids: str = Field(default="", description="Comma-separated user ids allowed role=admin")

    # MQTT / Hummingbot Remote Control
    mqtt_broker: str = Field(default="mosquitto", description="MQTT broker hostname")
    mqtt_port: int = Field(default=1883, description="MQTT broker port")
    mqtt_namespace: str = Field(default="hbot", description="MQTT topic namespace")
    mqtt_username: str = Field(default="hbot", description="MQTT broker username")
    mqtt_password: str = Field(default="", description="MQTT broker password (required by mosquitto)")

    # Paper Lab (isolated admin sandbox — never touches live pipeline)
    paper_lab_enabled: bool = Field(
        default=True, description="Enable isolated Paper Lab sandbox routes (/api/v1/lab/*)"
    )
    paper_starting_balance_usd: float = Field(
        default=2.77, description="Virtual paper account starting balance in USD"
    )
    paper_fee_pct: float = Field(
        default=0.001, description="Simulated taker fee fraction for paper fills (0.1%)"
    )
    paper_min_notional_usd: float = Field(
        default=5.0, description="Binance real minimum order floor (display awareness only, not enforced)"
    )
    paper_lab_state_file: str = Field(
        default="lab_paper_account.json", description="JSON snapshot path for the paper account"
    )

    # CORS. Empty means same-origin only (the frontend proxies /api through
    # nginx, so no cross-origin access is needed). Comma-separate explicit
    # origins to allow others; "*" is supported but disables credentials.
    cors_origins: str = Field(
        default="", description="Comma-separated allowed CORS origins (empty = same-origin only)"
    )

    # API Rate Limiting
    rate_limit_enabled: bool = Field(
        default=True, description="Enable per-client-IP sliding-window rate limiting"
    )
    rate_limit_per_minute: int = Field(
        default=300, description="Max requests per client IP per minute (sliding window)"
    )
    rate_limit_burst: int = Field(
        default=20, description="Burst allowance (requests in quick succession before strict window applies)"
    )

    # Whop Integration
    whop_webhook_secret: str = Field(default="", description="Whop webhook signing secret")

    # Telegram Integration (create a bot via @BotFather, then set the token here)
    telegram_bot_token: str = Field(default="", description="Telegram Bot API token from @BotFather")
    telegram_bot_username: str = Field(default="CryptoPulseBot", description="Telegram bot username (no @)")

    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
