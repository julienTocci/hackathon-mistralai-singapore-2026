"""FastAPI app with SQLite."""

import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from database import get_connection
from tools import tools, opinion_tools

import random
import asyncio
import os
from mistralai import Mistral

@asynccontextmanager
async def lifespan(app: FastAPI):
# Fix: use create_task, not create_local_task
    task = asyncio.create_task(update_pnl_background())
    yield
    # This stops the loop when you kill the server
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("Background PnL task stopped cleanly.")

app = FastAPI(title="boomberg", lifespan=lifespan)

api_key = "TOREPLACE"
model = "mistral-large-latest"
client = Mistral(api_key=api_key)
temperature = 0.1
top_p = 0.9

messages = [
    {
        "role": "system",
        "content": """
            You are a helpful assistant for a hedgefund. Your name is Boomberg, you are polite but your answers are straightforward.
            You will assist any questions by using the tools, combining the results of those into a meaningful concise answer.
            You can use the following tools to help answer the user's questions.
            NEVER update or do writing operations without asking for validation
        """
    }
]

# Opinion agent: separate client (same key), session and tools for /opinion endpoint
opinion_client = Mistral(api_key=api_key)
opinion_system_content = """
You are Boomberg's opinion agent. You receive trading flow updates (PnL or params changes) and give a short, insightful opinion.
Use the tools only to fetch current flow context if needed. You mainly use the web_search tool to find on the internet the latest news related to the updates. Use the web_search tool to find correlations with the following pnl updates. 
For example, if the overall marketmaking commodity lost a lot of money, give me the last news on commodities.
Keep answers concise and focused on what the updates might mean.
Also provide me with the URLS in your response.
"""

class ItemCreate(BaseModel):
    name: str
    team: str
    manager: str


class AnalysisResponse(BaseModel):
    name: str
    tradingflow: str
    employee: str
    dataframe: list[int]  # or list[float] if values can be floats
    notebook_link: str

class EmployeeResponse(BaseModel):
    name: str
    role: str
    team: str
    is_allocated_to_flow: str

class FlowResponse(BaseModel):
    name: str
    team: str
    manager: str
    short_description: str
    long_description: str
    last_pnl_snaphshot: int
    params: str
    asset_class: str
    created_at: str

class FlowUpdatesResponse(BaseModel):
    id: int
    tablename: str
    operation: str
    timestamp: str
    before: str
    after: str

class BoombergAnswer(BaseModel):
    answer : str
    tool_calls : str

class CallResponse(BaseModel):
    meet_url : str

class UpdateParamsResponse(BaseModel):
    response : str

@app.get("/")
def root():
    return {"message": "Hello from hackathon-mistral API"}


@app.get("/health")
def health():
    return {"status": "ok"}



@app.get("/answer", response_model=list[BoombergAnswer])
def get_answer(question: str):
    messages.append({"role": "user", "content": question})
    response = client.chat.complete(
        model=model,
        messages=messages,
        tools=tools,
        tool_choice="any",
        parallel_tool_calls=False,
        temperature = temperature,
        top_p = top_p
    )

    tool_calls =""
    max_loops = 8
    loop_count = 0
    messages.append(response.choices[0].message)
    while response.choices[0].message.tool_calls and loop_count < max_loops :
       # Print content in case we have interleaved tool calls and text content
        if response.choices[0].message.content:
            print("Assistant:")

        # Handle each tool call
        for tool_call in response.choices[0].message.tool_calls:

            function_name = tool_call.function.name # The function name to call
            function_params = json.loads(tool_call.function.arguments) # The function arguments
            function_result = names_to_functions[function_name](**function_params) # The function result
            function_payload = None
            if isinstance(function_result, BaseModel):
                function_payload = function_result.model_dump()
            elif isinstance(function_result, list) and function_result and isinstance(function_result[0], BaseModel):
                function_payload = [item.model_dump() for item in function_result]
            else:
                function_payload = function_result
            # Print the function call
            #print(f"Tool {tool_call.id}:", f"{function_name}({function_params}) -> {function_result}")

            # Add the function result to the messages list and call model
            messages.append({
                "role":"tool",
                "name":function_name,
                "content":json.dumps(function_payload),
                "tool_call_id":tool_call.id
            })
            tool_calls = tool_calls + "\n" + f"|| Calling {function_name} with params : {function_params}"

            # print(messages)
            response = client.chat.complete(
                model = model,
                messages = messages,
                tools = tools,
                temperature = temperature,
                top_p = top_p,
            )
            # print(f"RESPONSE : {response}")
    
        # Add the new response message to the messages list
            messages.append(response.choices[0].message)
        loop_count += 1

    # Print the final answer
    # print("Assistant:", response.choices[0].message.content)

    return [BoombergAnswer(answer=f"{response.choices[0].message.content}", tool_calls=f"{tool_calls}")]


@app.get("/opinion", response_model=list[BoombergAnswer])
def get_opinion(question: str):
    """Same logic as get_answer but with opinion_client, a fresh session (messages) per request, and opinion_tools."""
    opinion_messages = [
        {"role": "system", "content": opinion_system_content},
        {"role": "user", "content": question},
    ]
    webagent =opinion_client.beta.agents.create(
        model=model,
        name="Websearch Opinion Agent",
        instructions=opinion_system_content,
        tools=[{"type": "web_search"}],
        completion_args={
            "temperature": 0.3,
            "top_p": 0.95,
        }
    )
    response = opinion_client.beta.conversations.start(
        agent_id=webagent.id,
        inputs=question
    )

    print(response.outputs[0].content)
    return [BoombergAnswer(answer=f"{response.outputs[0].content}", tool_calls=f"No tool calls")]


@app.get("/tradingflow", response_model=list[FlowResponse])
def list_tradingflow():
    with get_connection() as conn:
        cur = conn.execute("SELECT name, team, manager, short_description, long_description, last_pnl_snaphshot, params, asset_class, created_at FROM tradingflow ORDER BY name")
        rows = cur.fetchall()
    return [
        FlowResponse(name=r["name"], team=r["team"], manager=r["manager"], short_description=r["short_description"], long_description=r["long_description"], last_pnl_snaphshot=r["last_pnl_snaphshot"], params = r["params"], asset_class = r["asset_class"], created_at=r["created_at"]) for r in rows
    ]


@app.get("/analysis", response_model=list[AnalysisResponse])
def list_analyses():
    with get_connection() as conn:
        cur = conn.execute("SELECT name, tradingflow, employee, dataframe, notebook_link FROM analysis ORDER BY name")
        rows = cur.fetchall()
    return [
        AnalysisResponse(
            name=r["name"],
            tradingflow=r["tradingflow"],
            employee=r["employee"],
            dataframe=json.loads(r["dataframe"]),  # DB stores JSON string -> list[int]
            notebook_link=r["notebook_link"],
        )
        for r in rows
    ]


@app.get("/employee", response_model=list[EmployeeResponse])
def list_employees():
    with get_connection() as conn:
        cur = conn.execute("SELECT name, role, team, is_allocated_to_flow FROM employee ORDER BY name")
        rows = cur.fetchall()
    return [
        EmployeeResponse(
            name=r["name"],
            role=r["role"],
            team=r["team"],
            is_allocated_to_flow=r["is_allocated_to_flow"] or "",
        )
        for r in rows
    ]

@app.get("/call/{name}", response_model=CallResponse)
def get_call(name: str):
    return CallResponse(
        meet_url="https://meet.google.com/mad-rjjt-gen"
    )

@app.get("/analysis/{name}", response_model=AnalysisResponse)
def get_analysis(name: str):
    with get_connection() as conn:
        cur = conn.execute(
            "SELECT name, tradingflow, employee, dataframe, notebook_link FROM analysis WHERE name = ?",
            (name,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return AnalysisResponse(
        name=row["name"],
        tradingflow=row["tradingflow"],
        employee=row["employee"],
        dataframe=json.loads(row["dataframe"]),
        notebook_link=row["notebook_link"],
    )


@app.get("/tradingflow/{name}", response_model=FlowResponse)
def get_tradingflow(name: str):
    with get_connection() as conn:
        cur = conn.execute(
            "SELECT name, team, manager, short_description, long_description, last_pnl_snaphshot, params, asset_class, created_at FROM tradingflow WHERE name = ?",
            (name,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Trading flow not found")
    return FlowResponse(
        name=row["name"],
        team=row["team"],
        manager=row["manager"],
        short_description=row["short_description"],
        long_description=row["long_description"],
        last_pnl_snaphshot=row["last_pnl_snaphshot"],
        params=row["params"],
        asset_class=row["asset_class"],
        created_at=row["created_at"],
    )

@app.get("/tradingflowupdates", response_model=list[FlowUpdatesResponse])
def get_tradingflowupdates(start_time: Optional[str] = None, after_id: Optional[int] = None):
    """Return CDC log entries (most recent first). Use start_time to get updates after that time; use after_id to get only updates with id > after_id (so you don't re-see already shown ones)."""
    try:
        with get_connection() as conn:
            if after_id is not None:
                if start_time:
                    cur = conn.execute(
                        "SELECT id, tablename, operation, timestamp, before, after FROM __cdc_log WHERE timestamp > ? AND id > ? ORDER BY id ASC LIMIT 500",
                        (start_time, after_id),
                    )
                else:
                    cur = conn.execute(
                        "SELECT id, tablename, operation, timestamp, before, after FROM __cdc_log WHERE id > ? ORDER BY id ASC LIMIT 500",
                        (after_id,),
                    )
            elif start_time:
                cur = conn.execute(
                    "SELECT id, tablename, operation, timestamp, before, after FROM __cdc_log WHERE timestamp > ? ORDER BY id DESC LIMIT 500",
                    (start_time,),
                )
            else:
                cur = conn.execute(
                    "SELECT id, tablename, operation, timestamp, before, after FROM __cdc_log ORDER BY id DESC LIMIT 50",
                )
            rows = cur.fetchall()
    except Exception:
        return []
    return [
        FlowUpdatesResponse(
            id=row["id"],
            tablename=row["tablename"],
            operation=row["operation"],
            timestamp=row["timestamp"],
            before=row["before"],
            after=row["after"],
        )
        for row in rows
    ]



@app.put("/tradingflow/{name}", response_model=FlowResponse)
def update_tradingflow_params(name:str, updates: str):
    with get_connection() as conn:
        conn.execute(
            "UPDATE tradingflow SET params = ? WHERE name = ?",
            (updates, name),
        )
        conn.commit()
    return UpdateParamsResponse(
        response=f"Updated params with new param set : {updates}"
    )

@app.put("/tradingflow/pnl/{name}", response_model=UpdateParamsResponse)
def update_tradingflow_pnl(name:str, newpnl: int):
    with get_connection() as conn:
        conn.execute(
            "UPDATE tradingflow SET last_pnl_snaphshot = ? WHERE name = ?",
            (newpnl, name),
        )
        conn.commit()
    return UpdateParamsResponse(
        response=f"Updated flow with new pnl set : {newpnl}"
    )

@app.get("/employee/{name}", response_model=EmployeeResponse)
def get_employee(name: str):
    with get_connection() as conn:
        cur = conn.execute(
            "SELECT name, role, team, is_allocated_to_flow FROM employee WHERE name = ?",
            (name,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Employee not found")
    return EmployeeResponse(
        name=row["name"],
        role=row["role"],
        team=row["team"],
        is_allocated_to_flow=row["is_allocated_to_flow"] or "",
    )


async def update_pnl_background():
    """Background task to randomize PnL every 5 seconds."""
    while True:
        try:
            with get_connection() as conn:
                # 1. Get all flow names
                cur = conn.execute("SELECT name, last_pnl_snaphshot FROM tradingflow")
                flows = cur.fetchall()

                for flow in flows:
                    # 2. Generate a random delta (e.g., between -100 and 100)
                    new_pnl = flow["last_pnl_snaphshot"] + random.randint(-100, 100)
                    
                    # 3. Update the DB
                    conn.execute(
                        "UPDATE tradingflow SET last_pnl_snaphshot = ? WHERE name = ?",
                        (new_pnl, flow["name"])
                    )
                conn.commit()
        except Exception as e:
            print(f"Error updating PnL: {e}")
            
        # 4. Wait for 5 seconds
        await asyncio.sleep(5)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


names_to_functions = {
    'list_tradingflow': list_tradingflow,
    'list_analyses': list_analyses,
    'list_employees': list_employees,
    'get_analysis': get_analysis,
    'get_employee': get_employee,
    'get_tradingflow': get_tradingflow,
    'get_call' : get_call, 
    'update_tradingflow_params': update_tradingflow_params
}

names_to_functions_opinion = {
    'list_tradingflow': list_tradingflow,
    'get_tradingflow': get_tradingflow,
}
