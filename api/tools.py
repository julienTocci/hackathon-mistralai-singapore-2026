"""Tool definitions for the API – used by the assistant to call endpoints."""

tools = [
    # List endpoints
    {
        "type": "function",
        "function": {
            "name": "list_tradingflow",
            "description": """
            Does not take any arguments or params.
            List all trading flows and their characteristics. 
            A Trading flow is a strategy running with some parameters, owned by a team and a manager and having specific properties and targeted asset classes.
            It also shows the current pnl of the flow in $.
            The returned objects contains : 
            - name : This is the name of the flow and it identifies it uniquely
            - team :  This is the name of team owning the flow
            - manager:This is the name of the employee (More information about this employee is available in the get_employee tool) owning the flow
            - short_description: This is the short overview description of the flow. Useful to give a short concise answer about what this flow is doing
            - long_description: This is the detailed description of the flow, it has to be used if anyone asks for details about how the flow works
            - last_pnl_snaphshot: This is the current pnl of the flow
            - params: Those are the current parameters that can be configured and modified for this flow. They control how the flow works.
            - asset_class: This is a comma separated list of the type of assets classes that are interacted with within this flow.""",
            "parameters": {
                "type": "object", 
                "properties": {
                    # "name": {
                    #     "type": "string",
                    #     "description": "This is the name of the flow and it identifies it uniquely",
                    # },
                    # "team": {
                    #     "type": "string",
                    #     "description": "This is the name of team owning the flow",
                    # },
                    # "manager": {
                    #     "type": "string",
                    #     "description": "This is the name of the employee (More information about this employee is available in the get_employee tool) owning the flow",
                    # },
                    # "short_description": {
                    #     "type": "string",
                    #     "description": "This is the short overview description of the flow. Useful to give a short concise answer about what this flow is doing",
                    # },
                    # "long_description": {
                    #     "type": "string",
                    #     "description": "This is the detailed description of the flow, it has to be used if anyone asks for details about how the flow works",
                    # },
                    # "last_pnl_snaphshot": {
                    #     "type": "integer",
                    #     "description": "This is the current pnl of the flow",
                    # },
                    # "params": {
                    #     "type": "string",
                    #     "description": "Those are the current parameters that can be configured and modified for this flow. They control how the flow works.",
                    # },
                    # "asset_class": {
                    #     "type": "string",
                    #     "description": "This is a comma separated list of the type of assets classes that are interacted with within this flow.",
                    # }
                }},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_analyses",
            "description": """
            Does not take any arguments or params.
            List all analyses existing. They contains information about the flow which is being analysed, who did the analysis and some additional informations
            The returned objects contains : 
            - name : This is the name of the analysis and it identifies it uniquely
            - tradingflow: This is the name of the trading strat or flow which is being analysed
            - employee : This is the name of the employee who did the analysis
            - notebook_link : This is a url link to a jupyter notebook of the analysis
            """,
            "parameters": {"type": "object", "properties": {
                    # "name": {
                    #     "type": "string",
                    #     "description": "This is the name of the analysis and it identifies it uniquely",
                    # },
                    # "tradingflow": {
                    #     "type": "string",
                    #     "description": "This is the name of the trading strat or flow which is being analysed",
                    # },
                    # "employee": {
                    #     "type": "string",
                    #     "description": "This is the name of the employee who did the analysis",
                    # },
                    # "notebook_link": {
                    #     "type": "string",
                    #     "description": "This is a url link to a jupyter notebook of the analysis",
                    # },
            }},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_employees",
            "description": """List all employees. Does not take any arguments or params.
            The returned objects contains : 
            - name : This is the name of the employee and it identifies it uniquely
            - team : This is the team of the employee
            - role: This is the job role of the employee (can be analyst or manager)
            - is_allocated_to_flow: This describe to which flow the employee is currently allocated. This can be empty which means the employee is not allocated to any flow right now.""",
            "parameters": {
                "type": "object", 
                "properties": {
                    # "name": {
                    #     "type": "string",
                    #     "description": "This is the name of the employee and it identifies it uniquely",
                    # },
                    # "team": {
                    #     "type": "string",
                    #     "description": "This is the team of the employee",
                    # },
                    # "role": {
                    #     "type": "string",
                    #     "description": "This is the job role of the employee",
                    # },
                    # "is_allocated_to_flow": {
                    #     "type": "string",
                    #     "description": "This describe to which flow the employee is currently allocated. This can be empty which means the employee is not allocated to any flow right now.",
                    # },
                }},
        },
    },
    # Get-by-name endpoints
    {
        "type": "function",
        "function": {
            "name": "get_analysis",
            "description": "Get a single analysis by name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The analysis name (e.g. analysis_001).",
                    }
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_tradingflow",
            "description": "Get a single trading flow by name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The trading flow name (e.g. marketmaking_crypto).",
                    }
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_employee",
            "description": "Get the information of a single employee using its name",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The employee name (e.g. lucas, nana).",
                    }
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_call",
            "description": "Returns a valid google meet url. The url is a link to the actual google meeting. The employee is also getting notified of the call and you should tell it when this tool is getting called.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The employee name (e.g. lucas, nana) to ping and invite in the google meet call",
                    }
                }
                },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_tradingflow_params",
            "description": "Updates one or more strategy parameters (e.g., mu, sigma, bips_from_mid). Use this to fine-tune the trading flow configuration.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The name of the trading flow of which to update the params",
                    },
                    "updates": {
                        "type": "string",
                        "description": "The new coma separated list of the params",
                    }
                },
                "required": ["updates"]
            }
        }
    }
]

# Opinion agent: read-only tools for context (no updates, no get_call). Use for /opinion endpoint.
opinion_tools = [
    {"type": "web_search"},
    {
        "type": "function",
        "function": {
            "name": "list_tradingflow",
            "description": "List all trading flows and their current PnL. Use to get context on flows when giving an opinion on updates.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_tradingflow",
            "description": "Get a single trading flow by name.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "The trading flow name."}},
                "required": ["name"],
            },
        },
    },
]
