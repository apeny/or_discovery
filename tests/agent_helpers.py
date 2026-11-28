import re

from or_discovery.config import Settings
from or_discovery.ingest import import_dataset
from or_discovery.llm import LLMResponse
from or_discovery.models import ResearchProject
from or_discovery.research_agent import ResearchAgent
from or_discovery.research_memory import ResearchMemory
from tests.helpers import FileTestCase


class SpyAdapter:
    def __init__(self, reply=None, provider="spy"):
        self.calls = []
        self.reply = reply
        self.provider = provider

    def complete(self, messages):
        self.calls.append(list(messages))
        text = "\n".join(message.content for message in messages)
        match = re.search(r"\[src:dataset:[^\]]+\]", text)
        citation = match.group() if match else ""
        content = self.reply if self.reply is not None else f"Assumptions: Descriptive analysis of the observed data.\nEvidence: {citation}\nUncertainty: Limited data cannot establish a universal proof."
        return LLMResponse(content=content, model="spy-model", provider=self.provider)


class AgentFileTestCase(FileTestCase):
    def setUp(self):
        super().setUp()
        self.csv = self.write("input.csv", "city,demand\nShanghai,10\nBeijing,20\n")
        self.paper = self.write("paper.md", "# Research note\n\nPAPER_EVIDENCE_MARKER: finite observations do not prove universal optimality.\n")
        self.project = ResearchProject("PROJECT_NAME_MARKER", "PROJECT_DESCRIPTION_MARKER", datasets=[import_dataset(self.csv)])
        self.memory = ResearchMemory(self.root / "memory")

    def session(self, **kwargs):
        return self.memory.create_session(self.project, **kwargs)

    def agent(self, adapter=None, **kwargs):
        return ResearchAgent(self.memory, adapter=adapter or SpyAdapter(), settings=Settings(), **kwargs)

