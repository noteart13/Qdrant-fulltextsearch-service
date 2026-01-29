from flask import Blueprint, request, jsonify, render_template
from app.services.search_service import SearchService

main = Blueprint('main', __name__)
search_service = SearchService()

@main.route('/')
def index():
    return render_template("index.html")

@main.route('/search', methods=['GET'])
def search():
    query = request.args.get('query', default='', type=str)
    results = search_service.search(query)
    # Wrap in 'docs' to match original API response structure
    return jsonify({'docs': results})

@main.route('/autocomplete', methods=['GET'])
def autocomplete():
    query = request.args.get('query', default='', type=str)
    results = search_service.autocomplete(query)
    return jsonify(results)

@main.route('/searchCompound', methods=['GET'])
def search_compound():
    query_all = request.args.get('queryAll', default=None, type=str)
    query_title = request.args.get('queryTitle', default=None, type=str)
    query_plot = request.args.get('queryPlot', default=None, type=str)
    
    results = search_service.search_compound(query_all, query_title, query_plot)
    return jsonify({'docs': results})

# Page Routes for Testing
@main.route('/autocomplete_test')
def index_autocomplete_page():
    return render_template("autocomplete_test.html")

@main.route('/highlight_title_test')
def index_highlight_title_test():
    return render_template("highlight_title_test.html")

@main.route('/highlight_fullplot_test')
def index_highlight_fullplot_test():
    return render_template("highlight_fullplot_test.html")

@main.route('/compound')
def index_compound():
    return render_template("compound.html")
