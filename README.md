# Research Paper Downloader 📄🚀

A simple, dependency-free Python script to search and download research papers by Title or DOI. It checks legal Open Access databases first and automatically falls back to Sci-Hub and LibGen mirrors if needed.

## Features
- **Zero Dependencies**: Uses only Python's built-in libraries (no need to `pip install` anything!).
- **Multi-layered Fetching**:
  1. **Semantic Scholar** Open-Access API
  2. **Unpaywall** API
  3. **Sci-Hub Mirrors** (with dynamic active domain resolver)
  4. **Library Genesis (LibGen) Mirrors** (queries multiple fallback URL structures)
- **Auto-naming**: Automatically sanitizes and names the PDF using the paper's actual title.
- **Auto-directory**: Saves all papers in a dedicated `Documents/Research Papers` folder by default.
- **SSL Bypass**: Automatically bypasses SSL certificate issues on community-run mirrors.

## Prerequisites
- Python 3.x installed on your system.

## How to Use

1. Clone or download `paper_fetcher.py`.
2. Run it using your terminal or command prompt:

### Download by DOI (Recommended)
```bash
python3 paper_fetcher.py -d 10.1145/3065386
```

### Download by Title
```bash
python3 paper_fetcher.py -t "Attention Is All You Need"
```

### Options
- `-o <path>`: Specify custom save path or custom filename.
- `--no-scihub`: Disable Sci-Hub fallback.
- `--no-libgen`: Disable LibGen fallback.

## Save Location
By default, all PDFs are saved to:
`~/Documents/Research Papers/`

## Integrating with AI Coding Assistants (Antigravity CLI, Claude Code, OpenCode)

Aap is tool ko apne AI assistants (jaise Antigravity CLI, Claude Code, ya OpenCode) ke sath connect karke automatically research papers download karwa sakte hain.

### 1. Set up an Alias (Highly Recommended)
AI assistants ko is script ka path yaad na rakhna pade, iske liye apne bash/zsh profile mein ek global alias add karein:

Open your `~/.bashrc` or `~/.zshrc` and add this line:
```bash
alias fetch-paper="python3 ~/paper_fetcher/paper_fetcher.py"
```
Profile reload karein:
```bash
source ~/.bashrc
```

### 2. Prompting the AI
Ab aap kisi bhi project mein kaam karte waqt apne AI assistant ko command run karne ke liye prompt de sakte hain. AI automatic aapke bash execution tool ka use karke script trigger karega:

**Example Prompts for AI:**
- *"Run the local `fetch-paper` command to download the paper 'Attention Is All You Need'."*
- *"Mera local tool `fetch-paper` run karke DOI '10.1145/3065386' wala paper download karo."*

AI paper ko download karega aur aapke local folder `~/Documents/Research Papers/` se check karke usko direct analyze kar sakega.
