"""Default skill taxonomy (data) and loader for buyer-supplied custom taxonomies.

Each entry: (canonical name, category, aliases). Aliases are matched
case-insensitively with technology-aware word boundaries. An alias starting
with ``re:`` is a raw regular expression; these are reserved for ambiguous
short names (C, R, Go) and are NOT accepted from custom taxonomy files.
"""
from __future__ import annotations

import json
from typing import List, Tuple

CATEGORIES = {
    "programming_languages": "Programming languages",
    "frameworks_libraries": "Frameworks & libraries",
    "databases": "Databases",
    "cloud": "Cloud platforms",
    "tools_devops": "Tools & DevOps",
    "technical_concepts": "Technical skills & concepts",
    "certifications": "Certifications",
    "custom": "Custom (from job requirements)",
}

# C / R / Go are only accepted in list-like contexts ("C, C++", "R/Python") or with qualifiers.
_LIST_CTX = r"(?=\s*(?:[,/;|)]|$|\s(?:and|or)\s))"

DEFAULT_TAXONOMY: List[Tuple[str, str, List[str]]] = [
    # Programming languages
    ("Python", "programming_languages", ["python", "python3", "python 3"]),
    ("Java", "programming_languages", ["java", "core java", "java 8", "java 11", "java 17"]),
    ("JavaScript", "programming_languages", ["javascript", "js", "ecmascript", "es6"]),
    ("TypeScript", "programming_languages", ["typescript"]),
    ("C++", "programming_languages", ["c++", "cpp"]),
    ("C#", "programming_languages", ["c#", "csharp", "c sharp"]),
    ("C", "programming_languages", ["c programming", "ansi c", "c language", "embedded c", r"re:(?<=[,/(:|]\s)(?-i:C)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:C)" + _LIST_CTX, r"re:^(?-i:C)" + _LIST_CTX]),
    ("Go", "programming_languages", ["golang", "go lang", r"re:(?<=[,/(:|]\s)(?-i:Go)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:Go)" + _LIST_CTX, r"re:^(?-i:Go)" + _LIST_CTX]),
    ("R", "programming_languages", ["r programming", "r language", "rstudio", r"re:(?<=[,/(:|]\s)(?-i:R)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:R)" + _LIST_CTX]),
    ("Rust", "programming_languages", ["rust"]),
    ("Kotlin", "programming_languages", ["kotlin"]),
    ("Swift", "programming_languages", ["swiftui", "re:(?-i:Swift)"]),
    ("Objective-C", "programming_languages", ["objective-c", "objective c", "objc"]),
    ("Ruby", "programming_languages", ["ruby"]),
    ("PHP", "programming_languages", ["php"]),
    ("Scala", "programming_languages", ["scala"]),
    ("Perl", "programming_languages", ["perl"]),
    ("Dart", "programming_languages", ["dart"]),
    ("MATLAB", "programming_languages", ["matlab"]),
    ("SQL", "programming_languages", ["sql", "t-sql", "pl/sql", "tsql"]),
    ("Bash/Shell", "programming_languages", ["bash", "shell scripting", "shell script", "zsh", "powershell"]),
    ("HTML", "programming_languages", ["html", "html5"]),
    ("CSS", "programming_languages", ["css", "css3", "scss", "sass"]),
    # Frameworks & libraries
    ("React", "frameworks_libraries", ["react", "react.js", "reactjs", "react js"]),
    ("React Native", "frameworks_libraries", ["react native"]),
    ("Angular", "frameworks_libraries", ["angular", "angularjs", "angular.js"]),
    ("Vue.js", "frameworks_libraries", ["vue", "vue.js", "vuejs", "nuxt", "nuxt.js"]),
    ("Next.js", "frameworks_libraries", ["next.js", "nextjs", "next js"]),
    ("Node.js", "frameworks_libraries", ["node.js", "nodejs", "node js"]),
    ("Express.js", "frameworks_libraries", ["express.js", "expressjs", "re:(?-i:Express)(?=\\s*(?:[,/;|)]|$))"]),
    ("Svelte", "frameworks_libraries", ["svelte", "sveltekit"]),
    ("jQuery", "frameworks_libraries", ["jquery"]),
    ("Redux", "frameworks_libraries", ["redux", "redux toolkit"]),
    ("Tailwind CSS", "frameworks_libraries", ["tailwind", "tailwindcss", "tailwind css"]),
    ("Bootstrap", "frameworks_libraries", ["bootstrap"]),
    ("Django", "frameworks_libraries", ["django", "django rest framework", "drf"]),
    ("Flask", "frameworks_libraries", ["flask"]),
    ("FastAPI", "frameworks_libraries", ["fastapi", "fast api"]),
    ("Spring", "frameworks_libraries", ["spring boot", "springboot", "spring framework", "spring mvc", "re:(?-i:Spring)(?=\\s*(?:[,/;|)]|$))"]),
    (".NET", "frameworks_libraries", [".net", "dotnet", ".net core", "dot net"]),
    ("ASP.NET", "frameworks_libraries", ["asp.net", "asp.net core", "asp.net mvc"]),
    ("Ruby on Rails", "frameworks_libraries", ["ruby on rails", "rails", "ror"]),
    ("Laravel", "frameworks_libraries", ["laravel"]),
    ("Flutter", "frameworks_libraries", ["flutter"]),
    ("TensorFlow", "frameworks_libraries", ["tensorflow", "tf.keras"]),
    ("PyTorch", "frameworks_libraries", ["pytorch", "torch"]),
    ("Keras", "frameworks_libraries", ["keras"]),
    ("scikit-learn", "frameworks_libraries", ["scikit-learn", "sklearn", "scikit learn"]),
    ("Pandas", "frameworks_libraries", ["pandas"]),
    ("NumPy", "frameworks_libraries", ["numpy"]),
    ("Apache Spark", "frameworks_libraries", ["apache spark", "pyspark", "spark"]),
    ("Hadoop", "frameworks_libraries", ["hadoop", "hdfs", "mapreduce"]),
    ("Hugging Face Transformers", "frameworks_libraries", ["hugging face", "huggingface", "transformers library"]),
    ("LangChain", "frameworks_libraries", ["langchain"]),
    ("OpenCV", "frameworks_libraries", ["opencv"]),
    ("spaCy", "frameworks_libraries", ["spacy"]),
    ("Selenium", "frameworks_libraries", ["selenium"]),
    ("Jest", "frameworks_libraries", ["jest"]),
    ("pytest", "frameworks_libraries", ["pytest"]),
    ("JUnit", "frameworks_libraries", ["junit"]),
    ("Cypress", "frameworks_libraries", ["cypress"]),
    ("GraphQL", "frameworks_libraries", ["graphql", "apollo graphql"]),
    # Databases
    ("PostgreSQL", "databases", ["postgresql", "postgres", "psql"]),
    ("MySQL", "databases", ["mysql"]),
    ("SQLite", "databases", ["sqlite"]),
    ("Microsoft SQL Server", "databases", ["sql server", "mssql", "ms sql"]),
    ("Oracle Database", "databases", ["oracle database", "oracle db", "oracle 19c", "oracle 12c"]),
    ("MariaDB", "databases", ["mariadb"]),
    ("MongoDB", "databases", ["mongodb", "mongo db", "mongo"]),
    ("Redis", "databases", ["redis"]),
    ("Cassandra", "databases", ["cassandra"]),
    ("DynamoDB", "databases", ["dynamodb", "dynamo db"]),
    ("Elasticsearch", "databases", ["elasticsearch", "elastic search", "opensearch"]),
    ("Neo4j", "databases", ["neo4j"]),
    ("Snowflake", "databases", ["snowflake"]),
    ("BigQuery", "databases", ["bigquery", "big query"]),
    # Cloud
    ("AWS", "cloud", ["aws", "amazon web services", "ec2", "aws lambda", "amazon s3", "aws s3", "cloudformation"]),
    ("Microsoft Azure", "cloud", ["azure", "microsoft azure"]),
    ("Google Cloud", "cloud", ["gcp", "google cloud", "google cloud platform"]),
    ("Firebase", "cloud", ["firebase"]),
    ("Heroku", "cloud", ["heroku"]),
    ("Vercel", "cloud", ["vercel"]),
    ("Netlify", "cloud", ["netlify"]),
    # Tools & DevOps
    ("Docker", "tools_devops", ["docker", "dockerfile", "docker compose", "docker-compose"]),
    ("Kubernetes", "tools_devops", ["kubernetes", "k8s", "eks", "aks", "gke", "helm"]),
    ("Terraform", "tools_devops", ["terraform"]),
    ("Ansible", "tools_devops", ["ansible"]),
    ("Jenkins", "tools_devops", ["jenkins"]),
    ("GitHub Actions", "tools_devops", ["github actions"]),
    ("GitLab CI", "tools_devops", ["gitlab ci", "gitlab-ci", "gitlab ci/cd"]),
    ("CI/CD", "tools_devops", ["ci/cd", "ci cd", "cicd", "ci/cd pipelines", "continuous integration", "continuous delivery", "continuous deployment"]),
    ("Git", "tools_devops", ["git"]),
    ("GitHub", "tools_devops", ["github"]),
    ("GitLab", "tools_devops", ["gitlab"]),
    ("Jira", "tools_devops", ["jira"]),
    ("Linux", "tools_devops", ["linux", "ubuntu", "unix", "red hat", "rhel", "centos"]),
    ("Nginx", "tools_devops", ["nginx"]),
    ("Apache Kafka", "tools_devops", ["kafka", "apache kafka"]),
    ("RabbitMQ", "tools_devops", ["rabbitmq"]),
    ("Apache Airflow", "tools_devops", ["airflow", "apache airflow"]),
    ("Tableau", "tools_devops", ["tableau"]),
    ("Power BI", "tools_devops", ["power bi", "powerbi"]),
    ("Microsoft Excel", "tools_devops", ["ms excel", "microsoft excel", "excel vba", r"re:(?-i:Excel)(?!\s+(?:at|in)\b)"]),
    ("Figma", "tools_devops", ["figma"]),
    ("Postman", "tools_devops", ["postman"]),
    ("Webpack/Vite", "tools_devops", ["webpack", "vite"]),
    ("Prometheus/Grafana", "tools_devops", ["prometheus", "grafana"]),
    # Technical skills & concepts
    ("REST APIs", "technical_concepts", ["rest api", "rest apis", "restful", "restful api", "restful apis", "restful services", "rest services"]),
    ("Microservices", "technical_concepts", ["microservices", "micro-services", "microservice architecture"]),
    ("gRPC", "technical_concepts", ["grpc"]),
    ("Machine Learning", "technical_concepts", ["machine learning", "ml"]),
    ("Deep Learning", "technical_concepts", ["deep learning", "neural networks", "neural network", "cnn", "rnn", "lstm"]),
    ("Natural Language Processing", "technical_concepts", ["natural language processing", "nlp"]),
    ("Computer Vision", "technical_concepts", ["computer vision", "image processing"]),
    ("Generative AI / LLMs", "technical_concepts", ["generative ai", "genai", "llm", "llms", "large language models", "large language model", "prompt engineering", "rag"]),
    ("Artificial Intelligence", "technical_concepts", ["artificial intelligence", "ai"]),
    ("MLOps", "technical_concepts", ["mlops", "ml ops", "mlflow", "kubeflow"]),
    ("Data Analysis", "technical_concepts", ["data analysis", "data analytics", "exploratory data analysis", "eda"]),
    ("Data Science", "technical_concepts", ["data science"]),
    ("Data Engineering", "technical_concepts", ["data engineering", "data pipelines", "data pipeline", "etl", "elt"]),
    ("Data Visualization", "technical_concepts", ["data visualization", "data visualisation", "matplotlib", "seaborn", "plotly", "d3.js"]),
    ("Statistics", "technical_concepts", ["statistics", "statistical analysis", "hypothesis testing", "a/b testing"]),
    ("Data Structures & Algorithms", "technical_concepts", ["data structures", "algorithms", "dsa"]),
    ("System Design", "technical_concepts", ["system design", "distributed systems", "scalable systems", "software architecture"]),
    ("Object-Oriented Programming", "technical_concepts", ["object-oriented", "object oriented", "oop", "oops"]),
    ("Unit Testing", "technical_concepts", ["unit testing", "unit tests", "test-driven development", "tdd", "automated testing"]),
    ("Agile/Scrum", "technical_concepts", ["agile", "scrum", "kanban"]),
    ("Responsive Design", "technical_concepts", ["responsive design", "responsive web design", "mobile-first"]),
    ("Web Accessibility", "technical_concepts", ["accessibility", "wcag", "a11y"]),
    ("Cybersecurity", "technical_concepts", ["cybersecurity", "cyber security", "information security", "penetration testing", "owasp"]),
    ("Networking", "technical_concepts", ["tcp/ip", "computer networks", "networking", "dns"]),
    # Certifications
    ("AWS Certification", "certifications", ["aws certified", "aws certification", "aws solutions architect", "aws certified developer", "aws cloud practitioner"]),
    ("Azure Certification", "certifications", ["az-900", "az-104", "az-204", "azure fundamentals", "azure administrator", "microsoft certified: azure"]),
    ("Google Cloud Certification", "certifications", ["google cloud certified", "professional cloud architect", "associate cloud engineer"]),
    ("Certified Kubernetes Administrator", "certifications", ["certified kubernetes administrator", "cka", "ckad"]),
    ("PMP", "certifications", ["pmp", "project management professional"]),
    ("Scrum Certification", "certifications", ["certified scrum master", "csm", "psm i", "professional scrum master"]),
    ("CISSP", "certifications", ["cissp"]),
    ("CompTIA Security+", "certifications", ["security+", "comptia security"]),
    ("Oracle Java Certification", "certifications", ["oracle certified professional", "ocpjp", "oracle certified java"]),
    ("TensorFlow Developer Certificate", "certifications", ["tensorflow developer certificate"]),
]


def load_custom_taxonomy(path: str, replace: bool = False) -> List[Tuple[str, str, List[str]]]:
    """Load a buyer-supplied taxonomy JSON file.

    Format: ``{"replace": false, "skills": [{"name": "Salesforce", "category": "tools_devops",
    "aliases": ["salesforce", "sfdc"]}]}``. Entries with the same name override defaults.
    """
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or not isinstance(payload.get("skills"), list):
        raise ValueError("taxonomy file must be a JSON object with a 'skills' list")
    replace = bool(payload.get("replace", replace))
    custom = []
    for item in payload["skills"][:2000]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError("each taxonomy skill needs a string 'name'")
        name = item["name"].strip()[:80]
        category = str(item.get("category", "custom"))[:40]
        aliases = item.get("aliases") or [name]
        if not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases):
            raise ValueError(f"aliases for '{name}' must be a list of strings")
        aliases = [a.strip().lower()[:80] for a in aliases[:30] if a.strip() and not a.startswith("re:")]
        if name and aliases:
            custom.append((name, category, aliases))
    if replace:
        return custom
    names = {entry[0].lower() for entry in custom}
    return [entry for entry in DEFAULT_TAXONOMY if entry[0].lower() not in names] + custom
