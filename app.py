from flask import Flask, render_template, request, send_file
import os
from markdown import markdown 

from brochure import BrochureGenerator

app = Flask(__name__)

@app.route('/', methods=['GET', 'POST'])
def home():
    rendered_html = None
    if request.method == 'POST':
        company_name = request.form['company']
        url = request.form['url']

        generator = BrochureGenerator(company_name, url)
        md_path = generator.generate()

        if md_path and os.path.exists(md_path):
            with open(md_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
            rendered_html = markdown(md_content)

    return render_template('index.html', brochure_html=rendered_html)

@app.route('/download/<filename>')
def download_file(filename):
    return send_file(f"output/{filename}", as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)
