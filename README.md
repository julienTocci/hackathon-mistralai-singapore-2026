![Boomberg](logo.png)

# Boomberg

A hedge fund assistant with a terminal UI. Pilot your firm with a single interface ! 

## Features
- **Infinite flexibility in data exploration :** The agent is doing the complex work of cross-checking all the APIs and Data to produce the best results.
- **Unlimited intelligence :** The more APIs you add, the more intelligent your agent is ! You just have to give as much food for its brain.
- **Super simple and concise API definitions :** You don't need to implement particular complex APIs apart from the getters/setters
- **Personal quant playground :** Your agent can produce code to validate your assumptions ! 
- **Easy interface :** Use your voice (Uses ElevenLabs Speech-to-Text streaming) or the Terminal input , whatever your prefer to interact with the agent.
- **Advisor room :** Your agent is constantly watching for changes in your data via a CDC process. It will then search the internet about news that could be factors in the data changes he sees (such as PNL wins and loss)
- **Pilot your algos :** Modify the parameters controlling your algos directly with the Terminal. The agent will always ask for validation !


## Project structure

```
hackathon-mistral/
├── api/                 # FastAPI backend (Mistral, tools, SQLite)
├── interface/           # Textual TUI (Boomberg terminal)
├── sqlite-cdc/          # CDC tooling for SQLite (optional)
└── README.md
```

## Setup

**Configuration:** 

Update the Mistral API key (and optionally the model) in `api/main.py` (lines 32–33) before running the API.

Update the ElevenLab API key in the `interface/main.py` (line 19)


1. **API** (from repo root):
   ```bash
   cd api

   uv run python fill_sqllite_data.py --clear && uv run python fill_sqllite_data.py # Refresh the data with the initial dataset
   uv run python -m uvicorn main:app --reload
   ```
2. **Setup CDC** (Uses : https://github.com/kevinconway/sqlite-cdc)
   ```bash
    cd sqlite-cdc
    go run cmd/sqlite-cdc-setup/main.go --db ../api/app.db --table tradingflow --setup
    go run cmd/sqlite-cdc-setup/main.go --db ../api/app.db --table employee --setup
    go run cmd/sqlite-cdc-setup/main.go --db ../api/app.db --table analysis --setup
   ```

3. **Interface** (from repo root):
   ```bash
   cd interface
   uv sync
   uv run python main.py
   ```

Ensure the API is running on `http://127.0.0.1:8000` before using the terminal.

## Usage

- **Main chat**: Type questions in the input; the assistant uses tools (list flows, get employee, schedule call, etc.) to answer. The agent will show the combination of tools it used to come to the result ! 
- **All updates**: Live stream of trading flow updates (CDC); only non-duplicate updates after start time.
- **Agent opinions**: Periodic opinion on recent PnL/param updates (separate agent and tools).
- **Modify the data**: Basic datasets are used to fill the DB but you can generate new data to play around  !

## Example questions you can ask to play around : 
### Simple questions
   ```bash
    Give me the lists of our trading flows at the company level
   ```
   ```bash
    What strategy is losing the most money today ?
   ```

   ```bash
   At a high level, What is this strategy doing ?
   ```  

   ```bash
   Let s do a call with her
   ```  

   ```bash
   I want to tune the strategy in the meantime so we stop bleeding money
   ```  
   ```bash
   Let's widen the trading, increase sigma by 5
   ```  
   ```bash
   Sum all the pnls of the firm
   ```  
   ```bash
   List me the full team of lucas
   ```  
   ```bash
   List me all the analysis for our commodities strats
   ```  

   ```bash
   Wow, I worked 2 full hours today, time to get off, put me 'in meeting' in all the communication systems, book me a plane ticket to saint barth and prepare an automated message saying that I am in meeting and I cannot answer
   ``` 

### Advanced questions (Agent will trigger multiple APIs to cross data)
   ```bash
   For the manager of the flow that is loosing the most money today. Where is this manager based ?
   ```  
   ```bash
   What's the PNL over all commodities strats ?
   ```  


## License

See project root for license information.
