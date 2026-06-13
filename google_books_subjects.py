import requests

def get_subjects_from_google_books(title, author=None):
    """
    Query Google Books API to get subjects (categories) for a book title (and optional author).
    Returns a string of categories joined by '; ', or 'General' if not found.
    """
    params = {
        'q': f'intitle:{title}' + (f'+inauthor:{author}' if author else ''),
        'maxResults': 1,
        'printType': 'books',
        'fields': 'items(volumeInfo/categories)'
    }
    try:
        response = requests.get('https://www.googleapis.com/books/v1/volumes', params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        items = data.get('items', [])
        if items:
            categories = items[0]['volumeInfo'].get('categories', None)
            if categories:
                return '; '.join(categories)
    except Exception as e:
        pass
    return 'General'
