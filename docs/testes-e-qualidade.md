# Testes e qualidade

```powershell
cd backend
python -m pytest   # 128 testes, usando o banco de teste (DATABASE_URL_TESTE)

cd ..\frontend
npm run lint
npm run build
```

Os testes **nunca tocam no banco real**: a configuração recusa rodar se `DATABASE_URL_TESTE` for igual ao banco de uso ou se o nome do banco não terminar em `_teste`.

> O frontend não tem testes automatizados: ele é conferido por `npm run lint` e `npm run build`.

**Observabilidade:** hoje o sistema registra os logs do servidor (uvicorn e FastAPI) e expõe a documentação em `/docs`. Como evolução, planeja-se um endpoint de verificação de saúde e métricas.
