#!/usr/bin/env python3
import os
import sys
import re
import json
import ssl
import urllib.request
import urllib.parse
from argparse import ArgumentParser

# Create unverified SSL context to bypass self-signed certificate verify issues on mirrors
ssl_context = ssl._create_unverified_context()

# Constants
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
UNPAYWALL_EMAIL = "paperfetcher_bot@example.com"
SCI_HUB_MIRRORS = [
    "https://sci-hub.se",
    "https://sci-hub.ru",
    "https://sci-hub.st",
    "https://sci-hub.ee"
]
LIBGEN_MIRRORS = [
    "https://libgen.li",
    "https://libgen.is",
    "http://libgen.rs",
    "http://libgen.st"
]

def resolve_dynamic_scihub_mirror():
    print_status("Resolving active Sci-Hub mirror dynamically...", "info")
    resolver_url = "https://sci-hub.now.sh"
    req = urllib.request.Request(resolver_url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=5, context=ssl_context) as response:
            resolved_url = response.geturl()
            resolved_url = resolved_url.rstrip("/")
            if "sci-hub" in resolved_url:
                print_status(f"Dynamically resolved active Sci-Hub mirror: {resolved_url}", "success")
                return resolved_url
    except Exception as e:
        print_status(f"Dynamic Sci-Hub resolution failed: {e}", "warning")
    return None

def print_status(msg, status_type="info"):
    colors = {
        "info": "\033[94m[*]\033[0m",
        "success": "\033[92m[+]\033[0m",
        "warning": "\033[93m[!]\033[0m",
        "error": "\033[91m[-]\033[0m"
    }
    prefix = colors.get(status_type, "[*]")
    print(f"{prefix} {msg}")

def make_request(url, headers=None, method="GET", data=None):
    if headers is None:
        headers = {}
    headers["User-Agent"] = USER_AGENT
    
    req = urllib.request.Request(url, headers=headers, method=method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=15, context=ssl_context) as response:
            return response.read(), response.getcode()
    except Exception as e:
        return None, str(e)

def sanitize_filename(name):
    # Remove invalid filename characters
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    # Replace spaces with underscores
    name = name.replace(" ", "_")
    return name[:150] # Limit length

def get_doi_and_title_from_crossref(title):
    print_status(f"Searching Crossref for title: '{title}'...", "info")
    query_encoded = urllib.parse.quote(title)
    # Search specifically by title, filter for articles (journal/proceedings), and use polite pool
    url = f"https://api.crossref.org/works?query.title={query_encoded}&filter=type:journal-article,type:proceedings-article&rows=1&mailto={UNPAYWALL_EMAIL}"
    
    content, code = make_request(url)
    if not content:
        print_status(f"Failed to query Crossref: {code}", "error")
        return None, None
        
    try:
        data = json.loads(content.decode('utf-8'))
        items = data.get("message", {}).get("items", [])
        if not items:
            return None, None
        
        doi = items[0].get("DOI")
        title_list = items[0].get("title", [])
        resolved_title = title_list[0] if title_list else title
        return doi, resolved_title
    except Exception as e:
        print_status(f"Error parsing Crossref response: {e}", "error")
        return None, None

def search_semantic_scholar(query):
    print_status(f"Searching Semantic Scholar for: '{query}'...", "info")
    query_encoded = urllib.parse.quote(query)
    fields = "title,externalIds,openAccessPdf"
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={query_encoded}&fields={fields}&limit=1"
    
    content, code = make_request(url)
    if not content:
        print_status(f"Failed to query Semantic Scholar: {code}", "error")
        return None
        
    try:
        data = json.loads(content.decode('utf-8'))
        papers = data.get("data", [])
        if not papers:
            return None
        return papers[0]
    except Exception as e:
        print_status(f"Error parsing Semantic Scholar response: {e}", "error")
        return None

def get_unpaywall_pdf(doi):
    print_status(f"Checking Unpaywall for DOI: {doi}...", "info")
    url = f"https://api.unpaywall.org/v2/{doi}?email={UNPAYWALL_EMAIL}"
    
    content, code = make_request(url)
    if not content:
        return None
        
    try:
        data = json.loads(content.decode('utf-8'))
        if data.get("is_oa"):
            best_location = data.get("best_oa_location", {})
            return best_location.get("pdf_url")
    except Exception as e:
        pass
    return None

def download_file(url, output_path):
    print_status(f"Downloading PDF from: {url}", "info")
    headers = {"User-Agent": USER_AGENT}
    req = urllib.request.Request(url, headers=headers)
    
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl_context) as response:
            with open(output_path, 'wb') as f:
                f.write(response.read())
        print_status(f"Successfully downloaded to: {output_path}", "success")
        return True
    except Exception as e:
        print_status(f"Failed to download file: {e}", "error")
        return False

def fetch_from_scihub(doi, output_path):
    print_status("Attempting Sci-Hub fallback...", "warning")
    for mirror in SCI_HUB_MIRRORS:
        url = f"{mirror}/{doi}"
        print_status(f"Trying Sci-Hub mirror: {url}", "info")
        
        content, code = make_request(url)
        if not content:
            continue
            
        html = content.decode('utf-8', errors='ignore')
        
        # Regex to find PDF URL in the HTML
        # Typically looks like: <embed type="application/pdf" src="url" id="pdf">
        # or <iframe src="url" id="pdf">
        pdf_match = re.search(r'id\s*=\s*["\']pdf["\']\s+src\s*=\s*["\']([^"\']+)["\']', html)
        if not pdf_match:
            pdf_match = re.search(r'src\s*=\s*["\']([^"\']+\.pdf[^"\']*)["\']', html)
            
        if pdf_match:
            pdf_url = pdf_match.group(1)
            
            # Resolve relative URLs
            if pdf_url.startswith("//"):
                pdf_url = "https:" + pdf_url
            elif pdf_url.startswith("/"):
                pdf_url = mirror + pdf_url
            elif not pdf_url.startswith("http"):
                pdf_url = mirror + "/" + pdf_url
                
            # Remove any query params or hash if they break download
            if download_file(pdf_url, output_path):
                return True
        else:
            # Let's check for direct download buttons or locations
            location_match = re.search(r'location.href\s*=\s*["\']([^"\']+\.pdf[^"\']*)["\']', html)
            if location_match:
                pdf_url = location_match.group(1)
                if pdf_url.startswith("//"):
                    pdf_url = "https:" + pdf_url
                elif pdf_url.startswith("/"):
                    pdf_url = mirror + pdf_url
                if download_file(pdf_url, output_path):
                    return True
                    
    print_status("Could not retrieve paper from Sci-Hub.", "error")
    return False

def fetch_from_libgen(doi, output_path):
    print_status("Attempting LibGen fallback...", "warning")
    for mirror in LIBGEN_MIRRORS:
        # Check multiple possible query formats for scientific papers on LibGen
        paths = [
            f"{mirror}/ads.php?doi={doi}",
            f"{mirror}/scimag/ads.php?doi={doi}",
            f"{mirror}/scimag/get.php?doi={doi}",
            f"{mirror}/scimag/index.php?doi={doi}"
        ]
        
        for url in paths:
            print_status(f"Trying LibGen URL: {url}", "info")
            content, code = make_request(url)
            if not content:
                continue
                
            html = content.decode('utf-8', errors='ignore')
            
            # 1. Look for GET link (typical in library.lol / libgen gateways)
            get_match = re.search(r'href\s*=\s*["\']([^"\']+)["\']\s*>[gG][eE][tT]</a>', html)
            if not get_match:
                get_match = re.search(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>[gG][eE][tT]</a>', html)
                
            # 2. Look for get.php style link (libgen.li / libgen.is style)
            if not get_match:
                get_match = re.search(r'href\s*=\s*["\'](get\.php\?[^"\']+)["\']', html)
                
            if get_match:
                pdf_url = get_match.group(1)
                # Resolve relative URLs
                if pdf_url.startswith("//"):
                    pdf_url = "https:" + pdf_url
                elif pdf_url.startswith("get.php"):
                    base_url = "/".join(url.split("/")[:3]) # e.g. https://libgen.li
                    pdf_url = base_url + "/" + pdf_url
                elif pdf_url.startswith("/"):
                    base_url = "/".join(url.split("/")[:3])
                    pdf_url = base_url + pdf_url
                    
                print_status(f"Found download link on LibGen: {pdf_url}", "success")
                if download_file(pdf_url, output_path):
                    return True
            else:
                # If page is successfully fetched but no link found, log it for debugging
                pass
                    
    print_status("Could not retrieve paper from LibGen.", "error")
    return False

def main():
    parser = ArgumentParser(description="Research Paper Finder & Downloader")
    parser.add_argument("-t", "--title", help="Title of the research paper")
    parser.add_argument("-d", "--doi", help="DOI of the research paper")
    parser.add_argument("-o", "--out", help="Output path/directory for the PDF")
    parser.add_argument("--no-scihub", action="store_true", help="Disable Sci-Hub fallback")
    parser.add_argument("--no-libgen", action="store_true", help="Disable LibGen fallback")
    
    args = parser.parse_args()
    
    # Dynamically resolve active Sci-Hub mirror at start
    if not args.no_scihub:
        dynamic_mirror = resolve_dynamic_scihub_mirror()
        if dynamic_mirror and dynamic_mirror not in SCI_HUB_MIRRORS:
            SCI_HUB_MIRRORS.insert(0, dynamic_mirror)
    
    if not args.title and not args.doi:
        parser.print_help()
        sys.exit(1)
        
    doi = args.doi
    title = args.title
    pdf_url = None
    
    # 1. Resolve DOI if not provided
    if not doi and title:
        # Check Semantic Scholar first
        s2_paper = search_semantic_scholar(title)
        if s2_paper:
            title = s2_paper.get("title", title)
            doi = s2_paper.get("externalIds", {}).get("DOI")
            # Check if Semantic Scholar has the open access PDF directly
            oa_pdf = s2_paper.get("openAccessPdf")
            if oa_pdf:
                pdf_url = oa_pdf.get("url")
                print_status("Found Open-Access PDF link on Semantic Scholar!", "success")
                
        # Fallback to Crossref for DOI
        if not doi:
            doi, crossref_title = get_doi_and_title_from_crossref(title)
            if crossref_title:
                title = crossref_title
                
    if not doi:
        print_status("Could not resolve DOI for the paper.", "warning")
        
    # Determine Output Filename
    filename = sanitize_filename(title if title else (doi.replace("/", "_") if doi else "downloaded_paper")) + ".pdf"
    
    if args.out:
        output_dir = args.out
    else:
        home_dir = os.path.expanduser("~")
        output_dir = os.path.join(home_dir, "Documents", "Research Papers")
        
    # Ensure directory exists
    try:
        os.makedirs(output_dir, exist_ok=True)
    except Exception as e:
        print_status(f"Could not create directory {output_dir}: {e}", "warning")
        output_dir = "."
        
    if os.path.isdir(output_dir):
        output_path = os.path.join(output_dir, filename)
    else:
        output_path = output_dir
        
    # 2. Try Open Access PDF URLs
    if pdf_url:
        if download_file(pdf_url, output_path):
            sys.exit(0)
            
    # Try Unpaywall with DOI
    if doi:
        pdf_url = get_unpaywall_pdf(doi)
        if pdf_url:
            print_status("Found Open-Access PDF link on Unpaywall!", "success")
            if download_file(pdf_url, output_path):
                sys.exit(0)
                
    # 3. Try Sci-Hub as Fallback
    if doi and not args.no_scihub:
        if fetch_from_scihub(doi, output_path):
            sys.exit(0)
            
    # 4. Try LibGen as Fallback
    if doi and not args.no_libgen:
        if fetch_from_libgen(doi, output_path):
            sys.exit(0)
            
    print_status("Could not download the paper. Please check the title/DOI or try again later.", "error")
    sys.exit(1)

if __name__ == "__main__":
    main()
