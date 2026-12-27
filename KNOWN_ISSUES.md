# Limites verificados e lacunas

- OAuth, escopos, renovação, métricas e postagem real estão bloqueados por dependência externa. Instagram requer URL HTTPS pública do próprio vídeo. Nenhum post foi enviado. TikTok é assistido.
- Execução local, uma máquina ligada e um worker. Sem hospedagem em nuvem, disponibilidade garantida, validação de máquina pessoal sem dependências ou auditoria de segurança de produção. Arquivos de mídia devem ser de fontes confiáveis. Não há isolamento de FFmpeg em contêiner dedicado.
- Login por e-mail local, recuperação por código. Sem login Google no estúdio. Importação de arquivo local e registro de referências. Sem download remoto nem seletor OAuth do Drive.
- Recorte inteligente por contraste, sem reconhecimento de rostos. Destaque de palavras estimado. Whisper e Ollama dependem de modelos locais ainda não exercitados. Sem validação de aceleração gráfica.
- Agendamento no worker local. Sem publishAt nativo do YouTube ou classificação garantida como Short. Análise de métricas sob demanda, sem comparação histórica de retenção ou distribuição por desempenho. Alertas do navegador exigem página aberta. Regras pré-definidas, sem construtor genérico.
- A janela de upload retoma com os mesmos arquivos. Ao atualizar ou navegar, salve ajustes antes para não perder rascunhos. Valide conteúdo, direitos, logo e cortes individualmente antes de aprovar um lote.
- O editor do Lovable relatou falha de compilação. A prévia direta abriu e o build isolado passou. Nenhuma API Python foi implantada ali.
- Revisar o estado da instalação pessoal e do processo na porta 8000. O instalador anterior à revisão 9b34730 permanece fixado em código anterior e deve ser substituído. Não alterar pastas de dados sem backup.
