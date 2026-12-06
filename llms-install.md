# Install NBrain MENA GS1 Pharma (SFDA RSD / Tatmeen / EDA) & Egypt Nafeza ACID MCP Server

```bash
git clone https://github.com/NBrain-Studio/nbrain-gs1-pharma-supply-mena.git
cd nbrain-gs1-pharma-supply-mena
pip install -e .
```

```json
{
  "mcpServers": {
    "nbrain-gs1-pharma-supply-mena": {
      "command": "python",
      "args": ["-m", "nbrain_gs1_mena.mcp_server"]
    }
  }
}
```
