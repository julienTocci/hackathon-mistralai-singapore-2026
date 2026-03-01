from textual.app import App, ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Header, Footer, Static, Input, RichLog, Button
import asyncio
import random
import requests
from datetime import datetime, timezone, timedelta
from typing import Optional
import websockets
import sounddevice as sd
import json 
import time
import base64
import numpy as np
from elevenlabs import AudioFormat, CommitStrategy, ElevenLabs, RealtimeAudioOptions
from pydub import AudioSegment


XI_API_KEY = "TOREPLACE"
# Endpoint for Scribe v2 Realtime
ELEVENLABS_WS_URL = "wss://api.elevenlabs.io/v1/speech-to-text/realtime"
elevenLabs = ElevenLabs(api_key=XI_API_KEY)

BOOMBERG_ASCII = r"""
      ____  ____  __  __ ____  _____ ____  _____  ______
     / __ )/ __ \/ __ \/  \/  / __ )/ ___// __ \ / ____/
    / __  / / / / / / / /\_/ / __  / __/ / /_/ // / __  
   / /_/ / /_/ / /_/ / /  / / /_/ / /___/ _, _// /_/ /  
  /_____/\____/\____/_/  /_/_____/_____/_/ |_| \____/
"""

class BoombergTerminal(App):
    """Bootstrap of Boomberg."""

    # Bloomberg-style dark theme with orange accents
    CSS = """
    #input-row {
        height: auto;
    }
    Input#query-input {
        width: 1fr;
    }
    Button#record-btn {
        width: 8;
        min-width: 8;
        margin: 0 0 0 1;
        background: #252525;
        color: #ccc;
        border: tall #444;
    }
    Button#record-btn:hover {
        color: #ccc;
        border: tall #555;
    }
    Button#record-btn.recording {
        background: #4a1515;
        color: #ff6666;
        border: tall #ff5555;
        text-style: bold;
    }
    Screen {
        background: #000000;
        color: #f0f0f0;
    }

    Header {
        background: #111111;
        color: #ff9f1c;
        text-style: bold;
    }

    Footer {
        background: #111111;
        color: #ff9f1c;
    }

    #body {
        padding: 1 2;
        height: 1fr;
    }

    #answer-row {
        height: 1fr;
    }

    Input#query-input {
        background: #050505;
        color: #f0f0f0;
        border: heavy #ff9f1c;
        padding: 0 1;
    }

    Input#query-input:focus {
        border: heavy #00e0ff;
    }

    RichLog#answer-window {
        background: #000000;
        color: #d0d0d0;
        border: heavy #303030;
        height: 1fr;
        width: 1.8fr;
    }

    #second-window {
        width: 1.2fr;
        padding: 0;
    }

    RichLog#graph-window {
        background: #000000;
        color: #d0d0d0;
        border: heavy #303030;
        height: 1.2fr;
        width: 1fr;
    }
    RichLog#opinion-window {
        background: #000000;
        color: #d0d0d0;
        border: heavy #303030;
        height: 1.2fr;
        width: 1fr;
    }
    #agentroom-panel {
        height: 1fr;
    }
    #agentroom-title,
    #opinion-panel-title {
        height: auto;
        padding: 0 0 0 0;
        color: #909090;
    }
    RichLog#agentroom-window {
        background: #000000;
        color: #909090;
        border: heavy #303030;
        height: 1fr;
        width: 1fr;
        padding: 0;
        margin: 0;
        min-height: 0;
    }
    #boomberg-ascii {
        color: #ff9f1c;
        padding: 0 0 1 0;
        height: auto;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        """Create the main layout: input on top, answer below."""
        yield Header(show_clock=True)
        # Main body: ASCII banner, input, then answer panes
        with Vertical(id="body"):
            yield Static(BOOMBERG_ASCII.strip("\n"), id="boomberg-ascii")
            with Horizontal(id="input-row"):
                yield Input(placeholder="Type or use Voice...", id="query-input")
                yield Button("🎤", id="record-btn")
            with Horizontal(id="answer-row"):
                yield RichLog(
                    id="answer-window",
                    auto_scroll=True,
                    highlight=True,
                    markup=True,
                )
                with Vertical(id="second-window"):
                    yield RichLog(
                        id="graph-window",
                        auto_scroll=True,
                        highlight=True,
                        markup=True,
                    )
                    with Vertical(id="opinion-panel"):
                        yield Static("", id="opinion-panel-title")
                        yield RichLog(
                            id="opinion-window",
                            auto_scroll=True,
                            highlight=True,
                            markup=True,
                        )
                    with Vertical(id="agentroom-panel"):
                        yield Static("[bold cyan]All updates[/]\n[dim]" + "─" * 18 + "[/]", id="agentroom-title")
                        yield RichLog(
                            id="agentroom-window",
                            auto_scroll=True,
                            highlight=True,
                            markup=True,
                        )
        yield Footer()

    def on_mount(self) -> None:
        """Initialize the answer window content once the app is mounted."""
        answer_log = self.query_one("#answer-window", RichLog)
        answer_log.write("[bold #ff9f1c]Boomberg Terminal ready.[/]\n")
        graph_log = self.query_one("#graph-window", RichLog)
        graph_log.write("[bold cyan]Graph / Live update view .[/]\n")
        self.set_interval(30, self.update_pnl_view)
        self.set_interval(10, self.update_agentroom_view)
        self.set_interval(60, self.ask_opinion_agent)
        self.next_opinion_at = datetime.now(timezone.utc) + timedelta(seconds=60)
        self.set_interval(1, self.update_opinion_timer)
        self.update_opinion_timer()
        self.update_lines: list[str] = []
        self.last_seen_update_id: Optional[int] = None
        self.updates_start_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        self.recording_task = None
        self.stop_signal = asyncio.Event()
        self.run_worker(self.update_pnl_view())

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "record-btn":
            if self.recording_task is None or self.recording_task.done():
                self.stop_signal.clear()
                self.recording_task = asyncio.create_task(self.stream_to_elevenlabs())
                event.button.label = "■"
                event.button.add_class("recording")
            else:
                # Signal the loop to finish gracefully
                self.stop_signal.set()
                event.button.label = "🎤"
                event.button.remove_class("recording")


    async def update_agentroom_view(self) -> None:
        """Fetch trading flow updates from the API and display in the agent room panel. Only new updates (after last_seen_update_id) are requested and appended."""
        params = {"start_time": self.updates_start_time}
        if self.last_seen_update_id is not None:
            params["after_id"] = self.last_seen_update_id

        def _fetch_updates():
            return requests.get(
                "http://127.0.0.1:8000/tradingflowupdates",
                params=params,
                timeout=5,
            )

        agentroom_log = self.query_one("#agentroom-window", RichLog)
        is_first = self.last_seen_update_id is None
        if is_first:
            agentroom_log.clear()

        try:
            resp = await asyncio.to_thread(_fetch_updates)
            resp.raise_for_status()
            data = resp.json()
            if not data:
                if is_first:
                    agentroom_log.write("[dim]No CDC updates yet.[/]\n")
                self.update_lines = self.update_lines if not is_first else []
                return
            PNL_KEY = "last_pnl_snaphshot"
            for upd in data:
                try:
                    before = json.loads(upd.get("before") or "{}") or {}
                    after = json.loads(upd.get("after") or "{}") or {}
                except Exception:
                    before, after = {}, {}
                all_keys = set(before) | set(after)
                changed = {k for k in all_keys if before.get(k) != after.get(k)}
                if not changed:
                    continue
                name = after.get("name", upd.get("tablename", "—"))
                value = after.get("params") if "params" in changed else None
                if value is None and PNL_KEY in changed:
                    value = after.get(PNL_KEY)
                if value is None:
                    value = next((after.get(k) for k in changed if k != "name"), "—")
                if value is None:
                    value = "—"
                line = f"{name}  →  {value}"
                self.update_lines.append(line)
                agentroom_log.write(f"[bold]{name}[/]  →  {value}\n")
            self.last_seen_update_id = max(upd["id"] for upd in data)
        except Exception as e:
            agentroom_log.write(f"[dim]Unable to load updates: {e}[/]\n")
            if is_first:
                self.update_lines = []

    def update_opinion_timer(self) -> None:
        """Update the Agent Opinions header with countdown until next opinion run."""
        try:
            title = self.query_one("#opinion-panel-title", Static)
            now = datetime.now(timezone.utc)
            if self.next_opinion_at and now < self.next_opinion_at:
                secs = int((self.next_opinion_at - now).total_seconds())
                title.update(f"[bold cyan]Agent Opinions[/] — next in [dim]{secs}s[/]\n[dim]" + "─" * 18 + "[/]")
            else:
                title.update(f"[bold cyan]Agent Opinions[/]\n[dim]" + "─" * 18 + "[/]")
        except Exception:
            pass

    async def ask_opinion_agent(self) -> None:
        """Called every minute: pass the stored update lines to the opinion agent; show reply in agent room. After sending, clear the list so those updates are not used again."""
        self.next_opinion_at = datetime.now(timezone.utc) + timedelta(seconds=60)
        if not self.update_lines:
            return
        prompt = (
            "Here is the last list of updates : \n\n"
            + "\n".join(self.update_lines)
        )
        self.run_worker(
            self._fetch_opinion_to_agentroom(prompt),
            exclusive=True,
            name="opinion-agent",
        )
        self.update_lines = []

    async def _fetch_opinion_to_agentroom(self, query: str) -> None:
        """Call the opinion API and write the agent's reply to the agent room panel."""
        def _call_api() -> requests.Response:
            return requests.get(
                "http://127.0.0.1:8000/opinion",
                params={"question": query},
                timeout=30,
            )

        opinion_log = self.query_one("#opinion-window", RichLog)
        try:
            opinion_log.write("[dim]Asking opinion on recent updates...[/]\n")
            response = await asyncio.to_thread(_call_api)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, list) and data:
                tool_calls = data[0].get("tool_calls", "")
                answer_text = data[0].get("answer", str(data[0]))
            else:
                tool_calls, answer_text = "", str(data)
            opinion_log.write(f"[bold #ff9f1c]Boomberg[/]: {tool_calls}\n")
            opinion_log.write(f"[bold #ff9f1c]Boomberg[/]: {answer_text}\n")
        except Exception as exc:
            opinion_log.write(f"[bold #ff5555]Boomberg[/]: Error: {exc}\n")

    async def update_pnl_view(self) -> None:
        """Update PnLs randomly via API, then fetch and display the latest PnL in the right panel."""
        def _fetch_flows():
            return requests.get("http://127.0.0.1:8000/tradingflow", timeout=5).json()

        def _update_pnl(name: str, newpnl: int):
            requests.put(
                f"http://127.0.0.1:8000/tradingflow/pnl/{name}",
                params={"newpnl": newpnl},
                timeout=5,
            )

        try:
            # 1. Fetch current flows
            flows = await asyncio.to_thread(_fetch_flows)
            # 2. Update each flow with a random PnL (current + random delta)
            for flow in flows:
                name = flow["name"]
                current = flow.get("last_pnl_snaphshot", 0)
                newpnl = current + random.randint(-100, 100)
                await asyncio.to_thread(_update_pnl, name, newpnl)
            # 3. Refetch and display
            flows = await asyncio.to_thread(_fetch_flows)
            total_pnl = sum(flow.get('last_pnl_snaphshot', 0) for flow in flows)
            # 2. Grab the window
            graph_log = self.query_one("#graph-window", RichLog)
            graph_log.clear()  # Clear old data for the "Live" effect
            
            graph_log.write("[bold cyan]LIVE PNL MONITOR[/]\n")
            graph_log.write("=" * 30 + "\n")

            # Scale bars by max absolute PnL so bars are comparable
            pnls = [flow['last_pnl_snaphshot'] for flow in flows]
            max_abs = max((abs(p) for p in pnls), default=1) or 1
            bar_width = 12

            # 3. Format each flow with a bar
            for flow in flows:
                name = flow['name']
                pnl = flow['last_pnl_snaphshot']
                ratio = pnl / max_abs  # -1 to 1
                filled = int(abs(ratio) * bar_width)
                filled = min(filled, bar_width)
                empty = bar_width - filled
                block = "█" * filled + "░" * empty
                color = "green" if pnl >= 0 else "red"
                sign = "+" if pnl >= 0 else ""
                graph_log.write(f"{name:<12} [{color}]{block}[/] {sign}{pnl}\n")
            total_color = "green" if total_pnl >= 0 else "red"
            total_ratio = total_pnl / max_abs
            total_filled = min(int(abs(total_ratio) * bar_width), bar_width)
            total_block = "█" * total_filled + "░" * (bar_width - total_filled)
            graph_log.write(f"[white]{'TOTAL':<12}[/] [{total_color}]{total_block}[/] [bold]{total_pnl}[/]\n")

        except Exception as e:
            # Silently fail or log to answer window if the API is down
            pass

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """When the user presses Enter in the input, schedule a background API call."""
        query = event.value.strip()
        # Clear the input field after submission
        event.input.value = ""
        answer_log = self.query_one("#answer-window", RichLog)

        if not query:
            answer_log.write("[#ff5555]Please type a question above, then press Enter.[/]\n")
            return

        # Show the question immediately and a loading message, and keep history
        answer_log.write("\n")
        answer_log.write(f"[bold cyan]User[/]: {query}\n")
        answer_log.write("[bold #ff9f1c]Boomberg[/]: Loading answer from API...\n")

        # Run the network call in a background worker so the UI stays responsive
        self.run_worker(self._fetch_answer(query), exclusive=True, name="api-call")

    async def _fetch_answer(self, query: str) -> None:
        """Background task to call the local API and push the result back to the UI."""

        def _call_api() -> requests.Response:
            return requests.get(
                "http://127.0.0.1:8000/answer",
                params={"question": query},
                timeout=30,
            )

        try:
            # Run the blocking HTTP call in a background thread
            response = await asyncio.to_thread(_call_api)
            response.raise_for_status()
            data = response.json()

            # API returns a list of BoombergAnswer objects: [{"answer": "..."}]
            if isinstance(data, list) and data:
                tool_calls = data[0].get("tool_calls", str(data[0]))
                answer_text = data[0].get("answer", str(data[0]))
            else:
                answer_text = str(data)

            # We are back on the main event loop thread here, so we can update the UI directly
            answer_log = self.query_one("#answer-window", RichLog)
            answer_log.write(f"[bold #ff9f1c]Boomberg[/]: {tool_calls}\n")
            answer_log.write(f"[bold #ff9f1c]Boomberg[/]: {answer_text}\n")
        except Exception as exc:
            answer_log = self.query_one("#answer-window", RichLog)
            answer_log.write(f"[bold #ff5555]Boomberg[/]: Error calling API: {exc}\n")


    async def stream_to_elevenlabs(self):
        """Streams audio to ElevenLabs following the Quickstart Cookbook pattern."""
        input_field = self.query_one("#query-input", Input)
        
        # 1. Use Headers for Auth (Fixes 403 errors)
        extra_headers = {
            "xi-api-key": XI_API_KEY
        }

        try:
            async with websockets.connect(ELEVENLABS_WS_URL, additional_headers=extra_headers) as ws:    
        #         # 2. REQUIRED: Send Initialization Config immediately after connecting
        #         # Based on ElevenLabs Cookbook, this 'initial_config' triggers the session
                bos_message = {
                    "language_code": "en",
                    "commit_strategy": "vad",
                    "vad_silence_threshold_secs": 0.5,
                    "vad_threshold": 0.4,
                    "min_speech_duration_ms": 100,
                    "min_silence_duration_ms": 100,
                    "model_id": "scribe_v2_realtime",
                    "include_timestamps": True,
                    "include_language_detection": True

                }
                await ws.send(json.dumps(bos_message))
                init_resp = await asyncio.wait_for(ws.recv(), timeout=2.0)
                # 3. Setup Mic Stream (16kHz Mono 16-bit PCM is the recommended standard)
                loop = asyncio.get_event_loop()
                queue = asyncio.Queue()
                CHUNK_TARGET_SIZE = 3000

                def audio_callback(indata, frames, time, status):
                    loop.call_soon_threadsafe(queue.put_nowait, indata.copy())

                with sd.InputStream(samplerate=16000, channels=1, dtype='int16', callback=audio_callback):
                    accumulated_audio = []
                    current_count = 0
                    while not self.stop_signal.is_set():
                        # Get chunk from mic
                        try:
                            audio_chunk = await asyncio.wait_for(queue.get(), timeout=0.05)
                            accumulated_audio.append(audio_chunk)
                            current_count += len(audio_chunk)
                            # 2. Only send if we've reached our target size (e.g., 200ms)
                            if current_count >= CHUNK_TARGET_SIZE:
                                # Concatenate the small chunks into one bigger block
                                full_block = np.concatenate(accumulated_audio, axis=0)
                                audio_message = {
                                    "message_type": "input_audio_chunk",
                                    "audio_base_64": base64.b64encode(full_block).decode('utf-8'),
                                    "commit": "False",
                                    "sample_rate": 16000
                                    # "commit": True, # BE CAREFUL: Usually you only set commit=True 
                                                    # if you want to force a final transcription.
                                                    # For live typing, usually leave it False or omit.
                                }
                                #self.query_one("#answer-window", RichLog).write(audio_message)
                                await ws.send(json.dumps(audio_message))
                                
                                # 3. Reset the buffer
                                accumulated_audio = []
                                current_count = 0
                        except asyncio.TimeoutError:
                            pass

                self.query_one("#answer-window", RichLog).write("finalizing transcript")
                final_block = np.concatenate(accumulated_audio, axis=0)

                await ws.send(json.dumps({
                    "message_type": "input_audio_chunk",
                    "audio_base_64": base64.b64encode(final_block).decode('utf-8'),
                    "commit": "True"
                }))
                try:
                    raw_resp = await asyncio.wait_for(ws.recv(), timeout=0.1)
                    raw_resp = await asyncio.wait_for(ws.recv(), timeout=0.1)
                    data = json.loads(raw_resp)
                    # self.query_one("#answer-window", RichLog).write(data["text"])

                    if "text" in data:
                        self.query_one("#answer-window", RichLog).write("lalal")
                        # Update the UI live as you speak
                        input_field.value = data["text"]
                        self.query_one("#answer-window", RichLog).write(data["text"])
                except asyncio.TimeoutError:
                    pass
                # raw_resp = await asyncio.wait_for(ws.recv(), timeout=0.2)

                end_time = time.time() + 1.2
                while time.time() < end_time:
                    pass
                raw_resp = await asyncio.wait_for(ws.recv(), timeout=0.2)
                data = json.loads(raw_resp)
                self.query_one("#answer-window", RichLog).write(data["text"])
                input_field.value = data.get("text")
                    # # Debug: see what the server is actually sending
                    # self.query_one("#answer-window", RichLog).write("ici")

                    # final_text = data.get("text") or data.get("transcript")
                    # if final_text:
                    #     input_field.value = final_text
                    #     self.query_one("#answer-window", RichLog).write(f"[bold green]Final:[/] {final_text}")
                    #     break # Found it! exit the drain loop
                
        except Exception as e:
            self.query_one("#answer-window", RichLog).write(f"[bold red]ElevenLabs Error:[/] {e}")
        finally:
            self.recording_task = None
            # Trigger the Boomberg backend logic once finished
            if input_field.value:
                self.on_input_submitted(Input.Submitted(input_field, input_field.value))
def main() -> None:
    BoombergTerminal().run()


if __name__ == "__main__":
    main()
