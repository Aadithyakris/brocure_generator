import os
import json
import requests
import ollama
from dotenv import load_dotenv
from bs4 import BeautifulSoup

# Optional
try:
    from IPython.display import display, Markdown, update_display
    ipy_available = True
except ImportError:
    ipy_available = False

from openai import OpenAI

# Load API key from .env
load_dotenv()
api_key = os.getenv('OPENAI_API_KEY')
if not api_key or not api_key.startswith('sk-'):
    print("❌ OpenAI API key not found. Switching to Ollama.")
    USE_OPENAI = False
else:
    USE_OPENAI = True

# Model selection
MODEL = 'gpt-4o-mini' if USE_OPENAI else 'llama3.2'

# OpenAI client
openai_client = OpenAI() if USE_OPENAI else None

# User-Agent header for web scraping
headers = {
    "User-Agent": "Mozilla/5.0"
}

# extract website content and links
class Website:
    def __init__(self, url):
        self.url = url
        response = requests.get(url, headers=headers)
        soup = BeautifulSoup(response.content, 'html.parser')
        self.title = soup.title.string if soup.title else "No title found"
        self.text = self.extract_text(soup)
        self.links = self.extract_links(soup)

    def extract_text(self, soup):
        if soup.body:
            for tag in soup.body(["script", "style", "img", "input"]):
                tag.decompose()
            return soup.body.get_text(separator="\n", strip=True)
        return ""

    def extract_links(self, soup):
        links = [link.get('href') for link in soup.find_all('a')]
        return [link for link in links if link and 'http' in link]

    def get_contents(self):
        return f"Webpage Title:\n{self.title}\nWebpage Contents:\n{self.text}\n\n"

# Class to handle LLM interactions
class LLMClient:
    def __init__(self, model=MODEL):
        self.model = model

    def get_relevant_links(self, website):
        link_system_prompt = """
        You are an API that takes a list of links and returns only the relevant ones for a company brochure.

         Return ONLY valid, compact JSON.
         Do NOT return explanations, markdown, or comments.

        Format:
        {
          "links": [
            {"type": "about", "url": "https://company.com/about"},
            {"type": "contact", "url": "https://company.com/contact"}
          ]
        }
        """

        user_prompt = f"""
        Here is the list of links from {website.url}:
        {', '.join(website.links)}
        """

        if USE_OPENAI:
            response = openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": link_system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
            )
            return json.loads(response.choices[0].message.content.strip())
        else:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": link_system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
            )
            result = response.get("message", {}).get("content", "").strip()
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                print(" Could not parse JSON. Skipping extra links.")
                return {"links": []}

    def generate_brochure(self, company_name, content):
        system_prompt = """
        You are a creative brochure writer. Write a short, fun, engaging, and informative company brochure.
        Include company values, services, career opportunities, and customer appeal if available.
        Format in clean, professional Markdown.
        """

        user_prompt = f"""
        Write a brochure for '{company_name}' using the following content:
        {content[:5000]}
        Respond in an arranged manner only, formatted in Markdown.
        """

        if USE_OPENAI:
            response_stream = openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                stream=True
            )
            full_text = ""
            for chunk in response_stream:
                full_text += chunk.choices[0].delta.content or ""
        else:
            response_stream = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                stream=True
            )
            full_text = ""
            for chunk in response_stream:
                if "message" in chunk:
                    full_text += chunk["message"]["content"] or ""

        # Save output
        os.makedirs("output", exist_ok=True)
        filename = f"output/{company_name.replace(' ', '_')}_brochure.md"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(full_text)

        print(f" Brochure saved to {filename}")
        if ipy_available:
            display(Markdown(full_text))
        
        return filename


# Main brochure generator class
class BrochureGenerator:
    def __init__(self, company_name, url):
        self.company_name = company_name
        self.url = url
        self.website = Website(url)
        self.llm_client = LLMClient()

    def generate(self):
        links = self.llm_client.get_relevant_links(self.website)
        content = self.website.get_contents()

        for link in links.get('links', []):
            try:
                linked_site = Website(link['url'])
                content += f"\n\nSection: {link['type']}\n"
                content += linked_site.get_contents()
            except Exception as e:
                print(f" Error processing {link['url']}: {e}")

        self.llm_client.generate_brochure(self.company_name, content)
        return f"output/{self.company_name.replace(' ', '_')}_brochure.md"



# Entry point
def main():
    company_name = "iqvia"
    url = "https://www.iqvia.com/"

    generator = BrochureGenerator(company_name, url)
    generator.generate()

if __name__ == "__main__":
    main()
