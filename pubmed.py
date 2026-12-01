"""Retrieve articles from PubMed via the NCBI E-utilities API (no API key needed)."""

import time
import xml.etree.ElementTree as ET

import requests

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "pubmed_pico_extractor"  # NCBI asks clients to identify themselves


def search(term, n_articles=20):
    """Return the PMIDs of the most relevant articles for a PubMed query."""
    r = requests.get(
        f"{BASE_URL}/esearch.fcgi",
        params={"db": "pubmed", "term": term, "retmax": n_articles,
                "sort": "relevance", "retmode": "json", "tool": TOOL},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["esearchresult"]["idlist"]


def fetch_articles(pmids):
    """Download articles by PMID. Articles without an abstract are skipped."""
    time.sleep(0.4)  # stay under NCBI's limit of 3 requests per second
    r = requests.get(
        f"{BASE_URL}/efetch.fcgi",
        params={"db": "pubmed", "id": ",".join(pmids), "retmode": "xml", "tool": TOOL},
        timeout=60,
    )
    r.raise_for_status()

    articles = []
    for art in ET.fromstring(r.content).findall(".//PubmedArticle"):
        # Structured abstracts are split into labelled sections (METHODS, RESULTS...)
        sections = []
        for sec in art.findall(".//Abstract/AbstractText"):
            text = "".join(sec.itertext()).strip()
            label = sec.get("Label")
            sections.append(f"{label}: {text}" if label else text)
        abstract = "\n".join(sections)
        if not abstract:
            continue

        articles.append({
            "pmid": art.findtext(".//PMID"),
            "title": "".join(art.find(".//ArticleTitle").itertext()).strip(),
            "journal": art.findtext(".//Journal/Title"),
            "year": art.findtext(".//JournalIssue/PubDate/Year")
                    or art.findtext(".//JournalIssue/PubDate/MedlineDate"),
            "abstract": abstract,
            # Curated by NLM indexers (e.g. "Review", "Randomized Controlled Trial")
            "publication_types": [t.text for t in art.findall(".//PublicationType")],
        })
    return articles


if __name__ == "__main__":
    for a in fetch_articles(search("atrial fibrillation smartwatch", n_articles=3)):
        print(f"[{a['pmid']}] {a['title']} ({a['journal']}, {a['year']})")
        print(f"  {a['publication_types']}")
        print(f"  {a['abstract'][:200]}...\n")
