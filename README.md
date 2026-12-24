# grabbag

A bunch of small technical projects.

| folder | what's in it |
|---|---|
| `FinSearch_25` | Credit score classification notebook, dataset and reports |
| `SOS_25` | Summer of Science 2025: RAG and agent notebooks with LangChain and LangGraph, and the reports |
| `cv_bootcamp` | Computer vision assignments: neural networks, CNNs, fine-tuning ResNet and image segmentation |
| `cold_mailer_app` | Cold email tool for internship outreach ([README](cold_mailer_app/README.md)) |

## Install
```bash
git clone https://github.com/silentlooop/grabbag.git
cd grabbag
python3 -m venv .venv
source .venv/bin/activate
pip install jupyter
```

Each notebook imports its own libraries (such as `scikit-learn`, `torch` or `langchain`); install the ones it needs.

## Run
```bash
jupyter notebook
```

Some notebooks load files from paths on my laptop. Change those to your own before running. The RAG notebooks also need a Groq API key.
