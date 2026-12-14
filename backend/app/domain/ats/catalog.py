"""Dicionário de habilidades (nome exibido -> sinônimos) e stopwords.

Os sinônimos devem estar em minúsculas e SEM acento (o texto é normalizado antes da busca).
Para ampliar, basta adicionar uma linha em SKILLS.
"""

SKILLS: dict[str, dict[str, list[str]]] = {
    "Dados e BI": {
        "Power BI": ["power bi", "powerbi", "pbi"],
        "DAX": ["dax"],
        "Power Query": ["power query", "linguagem m"],
        "Excel": ["excel", "planilhas", "vba", "macros", "tabela dinamica", "procv", "xlookup"],
        "SQL": ["sql", "t-sql", "tsql", "pl/sql", "plsql", "consultas sql"],
        "SQL Server": ["sql server", "mssql", "ssis", "ssas", "ssrs"],
        "PostgreSQL": ["postgresql", "postgres"],
        "MySQL": ["mysql", "mariadb"],
        "Oracle": ["oracle"],
        "MongoDB": ["mongodb", "mongo"],
        "Tableau": ["tableau"],
        "Looker": ["looker", "looker studio", "data studio"],
        "Qlik": ["qlik", "qlikview", "qlik sense"],
        "ETL": ["etl", "elt", "pipeline de dados", "pipelines de dados", "data pipeline"],
        "Modelagem de dados": [
            "modelagem de dados", "modelagem dimensional", "modelo estrela", "star schema", "data modeling",
        ],
        "Data Warehouse": ["data warehouse", "dw", "datawarehouse", "data lake", "lakehouse"],
        "Databricks": ["databricks"],
        "Spark": ["spark", "pyspark"],
        "Airflow": ["airflow"],
        "dbt": ["dbt"],
        "Snowflake": ["snowflake"],
        "Microsoft Fabric": ["microsoft fabric", "fabric"],
        "Estatística": ["estatistica", "statistics", "analise estatistica"],
        "Machine Learning": ["machine learning", "aprendizado de maquina", "ml"],
        "Pandas": ["pandas"],
        "NumPy": ["numpy"],
        "scikit-learn": ["scikit-learn", "sklearn"],
        "KPIs e indicadores": ["kpi", "kpis", "indicadores"],
        "Dashboards": ["dashboard", "dashboards", "paineis", "relatorios gerenciais"],
    },
    "Back-end": {
        "Python": ["python"],
        "FastAPI": ["fastapi"],
        "Django": ["django"],
        "Flask": ["flask"],
        "Java": ["java", "spring", "spring boot"],
        "C#/.NET": ["c#", ".net", "dotnet", "asp.net"],
        "Node.js": ["node.js", "nodejs", "node", "express"],
        "Go": ["golang"],
        "PHP": ["php", "laravel"],
        "APIs REST": ["api rest", "apis rest", "rest api", "restful", "apis", "api"],
        "GraphQL": ["graphql"],
        "Microsserviços": ["microsservicos", "microservicos", "microservices"],
        "Testes automatizados": ["testes automatizados", "testes unitarios", "pytest", "jest", "tdd", "unit tests"],
        "Mensageria": ["kafka", "rabbitmq", "mensageria", "sqs"],
    },
    "Front-end": {
        "JavaScript": ["javascript", "js"],
        "TypeScript": ["typescript", "ts"],
        "React": ["react", "react.js", "reactjs"],
        "Next.js": ["next.js", "nextjs"],
        "Vue": ["vue", "vue.js", "vuejs"],
        "Angular": ["angular"],
        "HTML": ["html", "html5"],
        "CSS": ["css", "css3", "sass", "scss"],
        "Tailwind": ["tailwind", "tailwindcss"],
    },
    "Nuvem e DevOps": {
        "AWS": ["aws", "amazon web services", "s3", "lambda", "ec2"],
        "Azure": ["azure"],
        "GCP": ["gcp", "google cloud", "bigquery"],
        "Docker": ["docker", "containers"],
        "Kubernetes": ["kubernetes", "k8s"],
        "CI/CD": ["ci/cd", "cicd", "github actions", "gitlab ci", "jenkins", "azure devops"],
        "Git": ["git", "github", "gitlab", "bitbucket"],
        "Linux": ["linux", "bash", "shell script"],
    },
    "Métodos e gestão": {
        "Scrum/Ágil": ["scrum", "agil", "agile", "kanban", "metodologias ageis", "sprint"],
        "Jira": ["jira", "confluence"],
        "Gestão de projetos": ["gestao de projetos", "project management", "pmo", "pmbok"],
        "Análise de requisitos": ["levantamento de requisitos", "analise de requisitos", "regras de negocio"],
        "Automação de processos": ["automacao", "rpa", "power automate", "automatizacao"],
    },
    "Idiomas": {
        "Inglês": ["ingles", "english"],
        "Espanhol": ["espanhol", "spanish"],
    },
    "Comportamentais": {
        "Comunicação": ["comunicacao", "communication", "boa comunicacao"],
        "Trabalho em equipe": ["trabalho em equipe", "teamwork", "colaboracao"],
        "Liderança": ["lideranca", "leadership", "lideranca de equipe"],
        "Resolução de problemas": [
            "resolucao de problemas", "problem solving", "pensamento analitico", "raciocinio logico",
        ],
        "Proatividade": ["proatividade", "proativo", "proativa"],
        "Organização": ["organizado", "organizada", "organizacao pessoal"],
    },
}

# Atalho: nome -> sinônimos (sem categoria)
SKILL_ALIASES: dict[str, list[str]] = {
    name: aliases for group in SKILLS.values() for name, aliases in group.items()
}
SKILL_CATEGORY: dict[str, str] = {
    name: category for category, group in SKILLS.items() for name in group
}

STOPWORDS: set[str] = set(
    """
    a o e de da do das dos em no na nos nas um uma uns umas para por pelo pela pelos pelas com sem
    sob sobre entre ate apos ao aos as se que ou mas como mais menos muito muita muitos muitas ser
    estar ter haver sera serao sao esta estao tem tera foi era eram ja nao sim seu sua seus suas
    nosso nossa nossos nossas voce voces ele ela eles elas isso isto aquilo este esta estes estas
    esse essa esses essas qual quais quando onde quem cada todo toda todos todas outro outra outros
    outras mesmo mesma tambem bem ainda so apenas pois porque assim entao etc via ex nivel area
    areas vaga vagas empresa empresas oportunidade oportunidades candidato candidata candidatos
    profissional profissionais experiencia experiencias conhecimento conhecimentos requisito
    requisitos desejavel desejaveis diferencial diferenciais beneficio beneficios atividade
    atividades responsabilidade responsabilidades atribuicoes descricao trabalho trabalhar atuar
    atuacao buscamos procuramos estamos time equipe pessoa pessoas forma parte junto dia dias ano
    anos mes meses horario local modelo regime contratacao clt pj salario vale refeicao alimentacao
    transporte plano saude odontologico seguro vida gympass hibrido presencial remoto home office
    cargo funcao junior pleno senior jr pl sr inclusiva diversidade venha faca fazer nossa nossas
    grande novos nova novas novo capacidade habilidade habilidades competencias boa bom boas bons
    alto alta forte fortes solido the and or of to in for with on at by from as is are be will an
    this that our your you we us who what which their they it its have has can must should would
    about into across within experience knowledge skills skill requirements required preferred plus
    years year team work working job role position company benefits strong good ability including
    """.split()
)
