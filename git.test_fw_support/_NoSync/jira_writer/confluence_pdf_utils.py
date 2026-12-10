"""
confluence_pdf_utils.py
----------------------
This module contains Confluence REST API and PDF generation logic, moved from jira-writer.py.
"""

import os
import requests
from fpdf import FPDF

def fetch_confluence_content_to_pdf(url, output_pdf_path):
	"""
	Fetches the main content from a Confluence page using the REST API and saves it as a PDF.
	Requires CONFLUENCE_API_TOKEN and CONFLUENCE_USER to be set in the environment.
	"""
	import re
	from html import unescape
	api_token = os.getenv("CONFLUENCE_API_TOKEN")
	user = os.getenv("CONFLUENCE_USER")
	if not api_token or not user:
		print("CONFLUENCE_API_TOKEN and CONFLUENCE_USER environment variables must be set.")
		return None
	# Extract base URL and page ID from the Confluence URL
	match = re.match(r"(https://[\w\.-]+)/(wiki|confluence)/spaces/.+/pages/(\d+)", url)
	if not match:
		print(f"Could not parse Confluence URL: {url}")
		return None
	base_url = match.group(1)
	page_id = match.group(3)
	api_url = f"{base_url}/wiki/rest/api/content/{page_id}?expand=body.storage,title"
	try:
		resp = requests.get(api_url, auth=(user, api_token))
		resp.raise_for_status()
		data = resp.json()
		title = data.get('title', 'Untitled')
		html_content = data.get('body', {}).get('storage', {}).get('value', '')
		# Remove HTML tags for a simple text version (or use html2text if available)
		try:
			from bs4 import BeautifulSoup
			soup = BeautifulSoup(html_content, "html.parser")
			text = soup.get_text(separator="\n")
		except ImportError:
			# Fallback: crude tag removal
			text = re.sub(r'<[^>]+>', '', html_content)
		text = unescape(text)
	except Exception as e:
		print(f"Failed to fetch {url} via API: {e}")
		return None
	pdf = FPDF()
	pdf.set_auto_page_break(auto=True, margin=15)
	pdf.add_page()
	pdf.set_font("Arial", size=12)
	pdf.multi_cell(0, 10, txt=title)
	pdf.ln(5)
	for line in text.splitlines():
		if line.strip():
			pdf.multi_cell(0, 10, txt=line.strip())
	pdf.output(output_pdf_path)
	print(f"Saved Confluence content to {output_pdf_path}")
	return output_pdf_path