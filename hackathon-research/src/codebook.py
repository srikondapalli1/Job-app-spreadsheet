"""Feature codebook. Every feature is a transparent regex rule over (title, tagline, full description, built-with tags).
These are PROXIES, not ground truth: they are validated against a hand-labelled sample (docs/validation.md)."""
import re
I = re.IGNORECASE
def R(*alts): return re.compile("|".join(alts), I)

# ---------- problem-space (domain) tags: multi-label ----------
DOMAINS = {
 "payments_checkout":      R(r"\bpayments?\b", r"\bcheckout\b", r"\bpay(?:s|ing)?\b(?! attention)", r"\bwallet", r"\bcard issuing|virtual cards?", r"\bremittance", r"\bsettlement"),
 "agent_commerce":         R(r"agent(?:ic)? (?:commerce|shopping|checkout|payments?|purchas)", r"(?:shopping|buying|purchasing|procurement) agent", r"ap2\b", r"agentic commerce", r"ucp\b", r"acp\b", r"agent wallet"),
 "micropayments_x402":     R(r"x402", r"micropayment", r"pay[- ]per[- ](?:use|call|request)", r"per[- ]request pay", r"streaming (?:payment|money)", r"machine[- ]to[- ]machine pay"),
 "fraud_scams":            R(r"\bfraud", r"\bscam", r"phishing", r"deepfake", r"social engineering", r"impersonat", r"account takeover", r"\bBEC\b", r"mule"),
 "aml_kyc_sanctions":      R(r"\baml\b", r"anti[- ]money", r"\bkyc\b", r"\bkyb\b", r"sanction", r"\bofac\b", r"money launder", r"know your (?:customer|agent|business)", r"\bsar\b", r"suspicious activity"),
 "compliance_regulatory":  R(r"complian", r"regulat", r"audit", r"governance", r"\bpolicy\b", r"mifid|\bgdpr|\bsox\b|psd2|\bdora\b|basel|fincen|\bsec\b filing|\bfdcpa"),
 "ap_invoicing":           R(r"accounts? payable", r"\bAP\b(?!I)", r"invoice", r"vendor", r"supplier", r"purchase order", r"three[- ]way match|3[- ]way match", r"bill pay"),
 "ar_collections":         R(r"accounts? receivable", r"\bAR\b(?!M)", r"collections?\b", r"dunning", r"overdue", r"late payment", r"cash application", r"\bdso\b"),
 "accounting_close_recon": R(r"reconcil", r"month[- ]end", r"\bclose\b", r"general ledger|\bgl\b|journal entr", r"bookkeep", r"accounting", r"variance", r"financial statement"),
 "treasury_cash":          R(r"treasury", r"cash ?flow", r"liquidity", r"cash management", r"\bfx\b|foreign exchange|hedg", r"working capital", r"runway"),
 "lending_credit":         R(r"\bloans?\b", r"lending", r"credit (?:score|scoring|risk|line|underwrit)", r"underwrit", r"mortgage", r"\bcovenant", r"syndicat", r"\bbnpl\b|buy now pay later", r"credit"),
 "trading_execution":      R(r"\btrad(?:e|es|er|ers|ing)\b", r"\border(?:s| book)\b", r"portfolio", r"hedge fund", r"market[- ]mak", r"alpaca", r"broker", r"execution"),
 "quant_research":         R(r"backtest", r"\bquant", r"alpha\b", r"sharpe", r"factor", r"signal", r"strateg(?:y|ies)", r"time[- ]series", r"forecast"),
 "prediction_markets":     R(r"prediction market", r"polymarket", r"kalshi", r"\bforecasting market", r"manifold market"),
 "investing_wealth":       R(r"invest(?:ing|ment|or)s?", r"wealth", r"robo[- ]?advis", r"financial advis", r"retirement", r"stock", r"equity research", r"\bETF\b", r"10-?k\b|earnings call"),
 "personal_finance":       R(r"personal financ", r"budget", r"saving", r"spending", r"expense", r"debt", r"financial literacy", r"student", r"allowance", r"bill split|split(?:ting)? (?:bills|expenses)", r"credit card"),
 "insurance":              R(r"insur", r"claims?\b", r"underwrit", r"parametric"),
 "tax":                    R(r"\btax(?:es|ation)?\b", r"\birs\b", r"\bvat\b|\bgst\b"),
 "banking_ops_service":    R(r"\bbank(?:s|ing)?\b", r"bunq", r"customer service", r"core banking", r"open banking", r"\biban\b|\bsepa\b|\bach\b|\bswift\b|\bwire\b"),
 "crypto_defi":            R(r"crypto", r"blockchain", r"stablecoin", r"\bdefi\b", r"on[- ]?chain", r"solana|ethereum|\bxrp|\bbase\b chain|smart contract|\bweb3\b|\btoken"),
 "risk_management":        R(r"\brisk\b", r"stress test", r"\bvar\b", r"drawdown", r"exposure", r"circuit breaker", r"kill ?switch"),
 "identity_authority":     R(r"mandate", r"spending (?:limit|polic|cap)", r"delegat", r"authori[sz]ation", r"permission", r"guardrail", r"know your agent|\bkya\b|agent (?:identity|passport|credential)", r"power of attorney", r"revoc"),
 "disputes_chargebacks":   R(r"disput", r"chargeback", r"refund", r"\breturns?\b"),
 "financial_education":    R(r"learn(?:ing)? (?:finance|investing|money)", r"financial (?:literacy|education)", r"tutor", r"gamif"),
 "smb_ops":                R(r"small business", r"\bsmbs?\b", r"\bsme\b", r"merchant", r"freelanc", r"restaurant|retail"),
}
# ---------- technical-approach tags ----------
TECH = {
 "llm_agent":        R(r"\bagent(?:s|ic)?\b", r"autonomous", r"tool[- ]?(?:use|calling)", r"function[- ]calling", r"langgraph|langchain|crewai|autogen|openai agents|adk\b|claude code|agent sdk"),
 "multi_agent":      R(r"multi[- ]?agent", r"agents? (?:collaborat|debate|negotiat|swarm|orchestrat)", r"crewai|autogen|swarm|a2a\b|agent[- ]to[- ]agent|supervisor agent|orchestrator"),
 "mcp_tools":        R(r"\bmcp\b", r"model context protocol"),
 "rag_retrieval":    R(r"\brag\b", r"retrieval", r"vector (?:db|database|store|search)", r"embedding", r"pinecone|weaviate|qdrant|chroma|pgvector|faiss|elasticsearch"),
 "memory_learning":  R(r"\bmemory\b", r"long[- ]term memory", r"persistent", r"\blearns?\b", r"learning from", r"self[- ]improv", r"self[- ]evol", r"feedback loop", r"cognee|mem0|letta|zep\b", r"remember", r"fine[- ]?tun", r"reinforcement"),
 "human_in_loop":    R(r"human[- ]in[- ]the[- ]loop|\bhitl\b", r"human approval|approval (?:flow|queue|step|workflow)", r"escalat", r"sign[- ]?off", r"review queue", r"human review", r"approve or reject|approve/reject", r"confirm(?:ation)? (?:before|from)"),
 "policy_guardrails":R(r"guardrail", r"policy engine", r"deterministic", r"rules? engine", r"allowlist|whitelist", r"spending (?:limit|polic|cap)", r"mandate", r"constraint", r"schema validat", r"verif(?:y|ier|ication)"),
 "simulation_backtest": R(r"simulat", r"backtest", r"sandbox", r"monte carlo", r"digital twin", r"synthetic data", r"paper trad"),
 "ml_forecasting":   R(r"xgboost|lightgbm|random forest|scikit|sklearn|lstm|transformer model|arima|prophet", r"\bml model|machine learning model|trained (?:a|on)", r"anomaly detection", r"classifier"),
 "graph_analysis":   R(r"\bgraph\b", r"neo4j", r"networkx", r"knowledge graph", r"cognee"),
 "voice_speech":     R(r"\bvoice\b", r"speech", r"whisper", r"elevenlabs", r"\btts\b|\bstt\b", r"twilio", r"phone call", r"vapi|retell", r"gemini live"),
 "vision_multimodal":R(r"multimodal|multi-modal", r"\bvision\b", r"\bocr\b", r"\bimages?\b", r"screenshot", r"video", r"photo", r"gpt-4o|gemini (?:pro|flash|2|3)|claude vision", r"document (?:parsing|ai|understanding)"),
 "onchain":          R(r"smart contract", r"solidity", r"on[- ]?chain", r"ethers|web3\.|viem|wagmi", r"solana|anchor\b", r"\bxrp|ripple", r"stellar", r"x402", r"erc-?20|usdc|stablecoin"),
 "workflow_orchestration": R(r"temporal\b", r"n8n", r"airflow|prefect|dagster", r"langgraph", r"state machine", r"workflow engine|workflow orchestrat", r"event[- ]driven|webhook"),
 "evaluation_benchmark": R(r"benchmark", r"\beval(?:s|uation)?\b", r"red[- ]?team", r"adversarial", r"test suite", r"accuracy", r"precision|recall|f1\b", r"ground truth"),
 "browser_automation": R(r"playwright|puppeteer|selenium", r"browser (?:agent|automation|use)", r"computer use", r"web scrap", r"browserbase|nimble|bright data|apify|firecrawl"),
 "conditional_execution": R(r"escrow", r"conditional (?:payment|execution|release)", r"milestone", r"release (?:when|funds|payment)", r"trigger(?:s|ed)? (?:a )?(?:payment|payout|transfer)", r"programmable (?:money|payment)", r"smart contract", r"parametric", r"if[- ]then", r"pay(?:s|ment)? (?:only )?(?:when|once|if|after)"),
 "realtime_streaming": R(r"real[- ]time", r"websocket", r"\bsse\b|server[- ]sent", r"kafka", r"streaming", r"live (?:feed|data|dashboard)"),
}
# ---------- characteristics ----------
BROAD = R(r"\bplatform\b", r"ecosystem", r"all[- ]in[- ]one", r"end[- ]to[- ]end", r"marketplace", r"\bsuite\b", r"full[- ]stack", r"infrastructure", r"\bframework\b", r"operating system|\bos\b for", r"everything", r"universal", r"one[- ]stop", r"\bhub\b", r"toolkit|\bsdk\b")
STD_ENT = R(r"fincen|ofac|\bsar\b|iso ?20022|\bach\b|\bswift\b|\bsepa\b|10-?k|10-?q|\bgaap\b|\bifrs\b|three[- ]way match|3[- ]way match|fdcpa|psd2|basel|mifid|\bkyc\b|\baml\b|covenant|\blma\b|syndicated|term sheet|netting|dso\b|nacha|plaid|swift mt|camt|pain\.001|journal entr|trial balance|accrual|\bdue diligence|chargeback|interchange|\bpci\b|reg e\b|reg z|\bsox\b|\bcecl\b|loan tape|waterfall|\bcusip\b|\bisin\b|\bfix protocol")
PERSONA = R(r"\bcfo\b", r"controller", r"treasurer", r"loan officer|credit analyst|underwriter", r"compliance (?:officer|analyst|team)", r"\baccountants?\b|bookkeeper", r"ap clerk|ap team|finance team", r"portfolio manager|\btraders?\b|analyst", r"small business owner|\bsmb\b|merchant|freelancer", r"grand(?:ma|mother|parent)|elderly|seniors?|older adults?", r"students?|college", r"gig workers?|immigrants?|families|parents", r"bank(?:'s)? (?:customers?|teller|analyst)", r"developers?|builders?")
TARGET_USER = [
 ("older_adults", R(r"grand(?:ma|mother|parent)|elderly|seniors?|older adults?")),
 ("consumers", R(r"consumers?|individuals?|families|students?|personal|everyday|users who|people who|gen z|retail (?:investor|user)")),
 ("smb_merchants", R(r"small business|\bsmbs?\b|\bsme\b|merchant|freelanc|restaurant|shop owner|solopreneur|startup founder")),
 ("finance_teams", R(r"\bcfo\b|controller|treasur|accountant|bookkeep|ap team|finance team|accounts payable|accounts receivable|\bfp&a|back[- ]office|finance department|procurement")),
 ("banks_fis", R(r"\bbanks?\b|financial institution|credit union|fintechs?|lender|\bfi\b|underwriter|loan officer|syndicat")),
 ("traders_investors", R(r"\btraders?\b|investors?|portfolio manager|hedge fund|quant|asset manage|analyst")),
 ("compliance_risk", R(r"compliance (?:officer|team|analyst)|\baml\b analyst|risk (?:officer|manager|team)|investigator|auditor")),
 ("developers_agents", R(r"developers?|builders?|agent (?:builders?|developers?)|ai agents? (?:need|can|to)|machine[- ]to[- ]machine|for agents")),
]
NUM_CLAIM = re.compile(r"\b\d+(?:\.\d+)?\s?(?:%|x\b|×|ms\b|seconds?\b|hours?\b|minutes?\b)|\$\s?\d[\d,.]*\s?(?:[kKmMbB]\b)?|\b(?:accuracy|precision|recall|f1|sharpe|sortino|auc)\b[^.\n]{0,25}\d|\breduc\w+ [^.\n]{0,40}by \d|\b\d+\s?(?:of|out of)\s?\d+ (?:tests?|cases?|invoices|transactions)")
EXT_API = R(r"stripe", r"plaid", r"twilio", r"alpaca", r"polygon", r"bunq", r"paypal", r"coinbase", r"sendgrid|resend|mailgun", r"quickbooks|xero|netsuite|sage\b", r"slack", r"gmail|google[- ]?(?:calendar|sheets|drive|workspace)", r"github", r"notion", r"stytch|auth0|clerk", r"yfinance|yahoo[- ]finance", r"alpha[- ]?vantage|finnhub|iex|tiingo|fred\b|sec[- ]edgar|edgar", r"binance|kraken|ccxt|uniswap|1inch|chainlink|pyth", r"polymarket|kalshi", r"you\.com|tavily|serp|exa\b|brave[- ]search|perplexity", r"plaid|mx\b|finicity|yodlee|teller", r"wise\b|revolut|adyen|checkout\.com|square|shopify|woocommerce|mastercard|visa\b", r"salesforce|hubspot|zapier|airtable|linear|jira", r"mongodb|supabase|firebase|snowflake|databricks|bigquery", r"nimble|apify|bright data|firecrawl|browserbase")
SPONSOR_STOP = {"devpost", "hackathon", "the", "inc", "ai", "api", "labs", "platform"}
UI_STACK = R(r"react|next\.?js|vue|svelte|angular|flutter|swift(?:ui)?|kotlin|react[- ]native|streamlit|gradio|tailwind|html|css|figma|vercel|three\.js|expo|chakra|shadcn|framer")
UI_WORDS = R(r"dashboard", r"\bui\b|user interface", r"mobile app", r"web app", r"chat(?:bot| interface)?", r"frontend|front-end", r"\bapp\b")
LLM_MODELS = R(r"claude|anthropic", r"gpt|openai", r"gemini|vertex|google ai", r"llama|meta", r"mistral|mixtral", r"qwen|deepseek|kimi|minimax|glm\b", r"cohere", r"grok|xai", r"nova\b|bedrock")
SELF_AGENT_WORDS = R(r"\bagent(?:s|ic)?\b")
