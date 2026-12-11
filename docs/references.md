# References and credits

All citations for this project are listed here. Two are also noted at the top of the source files that use them
(`pipeline/judge.py`, `pipeline/ror_context.py`). Check the details of each entry before citing it in print.

## Methods we followed or used
1. Zheng, L., Chiang, W.-L., Sheng, Y., et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* NeurIPS Datasets and
   Benchmarks. arXiv:2306.05685. Used in `pipeline/judge.py`: every pair of names is judged twice, once in each order, to control position bias.
2. Sundaram et al. (2024). PubMed ID 40417549. The idea of grounding a language model in a structured knowledge base inspired
   `pipeline/ror_context.py`. *(Add the full title and journal from PubMed.)*
3. Reimers, N., and Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.* EMNLP-IJCNLP.
   arXiv:1908.10084. The `sentence-transformers` library behind the embedding experiments.
4. Wang, W., Wei, F., Dong, L., et al. (2020). *MiniLM: Deep Self-Attention Distillation for Task-Agnostic Compression of Pre-Trained
   Transformers.* NeurIPS. arXiv:2002.10957. The model family of `all-MiniLM-L6-v2`, used for the embedding baselines.
5. Wilson, E. B. (1927). *Probable inference, the law of succession, and statistical inference.* Journal of the American Statistical
   Association 22(158): 209-212. The 95% intervals in the audit and the poster.

## Data and registries
6. Pampel, H., Vierkant, P., Scholze, F., et al. (2013). *Making Research Data Repositories Visible: The re3data.org Registry.*
   PLoS ONE 8(11): e78080. The registry this project works on: https://www.re3data.org
7. Research Organization Registry (ROR): https://ror.org. Used for ROR matching and as a hint in the editor review sheets.

## Software and services
8. RapidFuzz (Max Bachmann): fuzzy string matching. https://github.com/rapidfuzz/RapidFuzz
9. `sentence-transformers/all-MiniLM-L6-v2` on Hugging Face: the off-the-shelf and fine-tuned embedding model.
10. `gpt-oss-120b` (OpenAI, open weights), served through Groq: the AI judge that labeled sample pairs for testing.
11. Purdue RCAC Negishi cluster (Slurm): where fine-tuning and labeling jobs ran. https://www.rcac.purdue.edu
12. pandas, openpyxl, psycopg2, pytest, flake8 and GitHub Actions for data handling, the Excel workbooks, the database, tests and CI.

## Who did what
See `docs/AUTHORSHIP.md` for which code was written by Ekam and which was written with AI assistance (Claude / Claude Code).
