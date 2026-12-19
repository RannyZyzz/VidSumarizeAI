# VidSumarizeAI

Aplicação em Python e Streamlit para extrair o áudio de um vídeo, transcrever com Whisper e gerar um resumo em Markdown com o Gemini.

O repositório é [RannyZyzz/VidSumarizeAI](https://github.com/RannyZyzz/VidSumarizeAI).

## Funcionalidades

- Processa vídeos (MP4, MKV, MOV, AVI, WebM) e áudios (MP3, WAV, M4A).
- Converte o áudio para fala em WAV 16 kHz mono, em vez de MP3 a 320 kbps.
- Transcreve com Whisper. O modelo fica em cache e não é recarregado a cada arquivo.
- Resume com o SDK oficial `google-genai`. O modelo padrão é `gemini-3.5-flash-lite` e pode ser trocado por `GEMINI_MODEL`.
- Permite trazer a chave na interface (BYOK). Ela fica só na memória da sessão.
- Mostra o erro real do FFmpeg ou do Gemini e não trata falha como sucesso.
- Oferece download da transcrição (`.txt`) e do resumo (`.md`).

## Pré-requisitos

- Python 3.11 ou superior (o Docker usa 3.12).
- Uma chave do Gemini, se você quiser resumo: [Google AI Studio](https://aistudio.google.com/app/apikey).
- Docker e Docker Compose, apenas se for rodar no container.
- FFmpeg no sistema é opcional. O pacote `imageio-ffmpeg` traz um binário; o container também instala o FFmpeg do sistema.

## Rodar com Docker

```bash
git clone https://github.com/RannyZyzz/VidSumarizeAI.git
cd VidSumarizeAI
cp .env.example .env
```

Edite o `.env` e coloque a chave só nesse arquivo local. Ele não é versionado. A chave também pode ficar em branco: a interface pede a chave na hora e não a grava.

```bash
docker compose up --build
```

Abra [http://localhost:8501](http://localhost:8501).

A imagem não recebe `GEMINI_API_KEY` em `ARG` nem em `ENV` de build. O Compose injeta a variável só quando o container sobe. O processo roda com o usuário `1000`. Se a pasta montada recusar gravação:

```bash
mkdir -p transcricao Resposta_IA
sudo chown -R 1000:1000 transcricao Resposta_IA
```

O áudio temporário é apagado ao final. Transcrições e resumos ficam em `transcricao/` e `Resposta_IA/`.

## Rodar localmente

```bash
git clone https://github.com/RannyZyzz/VidSumarizeAI.git
cd VidSumarizeAI
python -m venv .venv
```

Linux e macOS:

```bash
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

Instale o PyTorch para CPU antes do restante, para não baixar o wheel CUDA:

```bash
python -m pip install --upgrade pip
python -m pip install torch==2.16.0+cpu torchaudio==2.11.1+cpu --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
cp .env.example .env
```

Linux e macOS, para carregar o `.env` no shell:

```bash
set -a && source .env && set +a
streamlit run app.py
```

No Windows, defina as variáveis na sessão ou digite a chave na barra lateral. `streamlit run index.py` continua funcionando.

O primeiro uso de um tamanho do Whisper baixa o modelo para o cache do usuário. Tamanhos aceitos: `tiny`, `base`, `small`, `medium`, `large` e `turbo`. O idioma padrão é a detecção automática; `WHISPER_LANGUAGE=pt` fixa português.

## Modos

| Modo | O que acontece |
| --- | --- |
| Processar vídeo do início ao fim | Extrai o áudio, transcreve e, se você confirmar, resume |
| Importar apenas áudio | Normaliza o áudio e segue o mesmo fluxo |
| Importar apenas transcrição | Lê um `.txt` (UTF-8 ou Latin-1) e só então pode enviar ao Gemini |
| Somente transcrição | Caixa marcada nos modos de mídia: não chama o Gemini |

Nada é gravado nem enviado antes da confirmação. Cancelar nessa etapa desfaz a intenção e não chama Whisper nem Gemini. Depois que a execução começa, ela segue até o fim: a interface não finge que um botão interrompe o trabalho no meio.

Se o FFmpeg ou o Gemini falhar, a tela mostra o erro. A mensagem de erro não é salva como resumo. A transcrição já obtida continua disponível para download.

## Testes

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Os testes usam dublês para Whisper, Gemini e FFmpeg. Não é preciso de chave nem de GPU.

## Estrutura

| Caminho | Função |
| --- | --- |
| `app.py` | Interface Streamlit |
| `index.py` | Atalho compatível com o comando antigo |
| `vidsummarize/` | Configuração, áudio, transcrição, resumo e pipeline |
| `configurar_streamlit.py` | Gera `.streamlit/config.toml` sem segredos |
| `tests/` | Testes de pytest |
| `Dockerfile` | Imagem CPU, dependências a partir de `requirements.txt` |
| `docker-compose.yml` | Sobe o serviço com a chave só em runtime |
| `.env.example` | Modelo das variáveis, sem chave real |

## Segurança e privacidade

- Não commite `.env`. Use `.env.example` como modelo.
- A chave não entra nas camadas da imagem. Passe `GEMINI_API_KEY` ao iniciar o container ou digite a chave na barra lateral. A digitada na interface não é escrita em disco.
- Uma versão antiga deste repositório chegou a versionar `.env`. O arquivo atual foi tirado do Git, mas o segredo pode continuar nos commits antigos. **Revogue essa chave no [Google AI Studio](https://aistudio.google.com/app/apikey) e crie outra.** Não reutilize uma chave que já passou por um repositório. Reescrever o histórico exige force-push e não foi feito aqui.
- O resumo envia o texto da transcrição para a API Gemini. Não envie conteúdo que você não possa compartilhar com o Google.
- Uploads usam nomes higienizados e um diretório temporário exclusivo. Esse diretório é apagado ao final, inclusive quando a extração falha.
- O limite de upload do Streamlit neste projeto é 1000 MB, em `.streamlit/config.toml`.

Sugestão de topics no GitHub: `python`, `streamlit`, `whisper`, `gemini`, `ffmpeg`, `docker`, `speech-to-text`, `summarization`.

## Tecnologias

- Python 3.12
- [Streamlit](https://streamlit.io/) 1.68
- [openai-whisper](https://github.com/openai/whisper) 20250625
- [google-genai](https://github.com/googleapis/python-genai) 3.12, modelo padrão `gemini-3.5-flash-lite`
- FFmpeg
- Docker

O pacote antigo `google-generativeai` e o modelo `gemini-2.5-flash` não são mais usados. Em dezembro de 2026, `gemini-2.5-flash` já encaminha para a linha 3.5 Flash-Lite.

## Perguntas frequentes

### O Whisper usa GPU?

A imagem instala PyTorch para CPU, sem `torchvision`. Para GPU NVIDIA, instale o PyTorch correspondente no ambiente local e mantenha o restante do `requirements.txt`.

### Onde ficam os arquivos?

`transcricao/` recebe o `.txt` e `Resposta_IA/` recebe o `.md`. Um novo processamento com o mesmo nome substitui o arquivo anterior. O áudio normalizado não é mantido.

## Licença

MIT. Veja [LICENSE](LICENSE).

## Contribuindo

Abra uma issue ou um pull request. Rode `python -m pytest` antes de enviar.

## Contato

[Ranniêr Reis no LinkedIn](https://br.linkedin.com/in/ranni%C3%AAr-reis-6a2983a1).
