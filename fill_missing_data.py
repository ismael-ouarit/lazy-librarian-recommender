#!/usr/bin/env python3
"""
Script to fill missing values in items.csv using Google Books API.
Reads items.csv, queries Google Books API for missing data, and outputs a new CSV.
"""

import pandas as pd
import requests
import time
from typing import Dict, Optional
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Google Books API configuration
GOOGLE_BOOKS_API_URL = "https://www.googleapis.com/books/v1/volumes"
RATE_LIMIT_DELAY = 0.1  # Delay between API calls to avoid rate limiting


def search_google_books(isbn: str = None, title: str = None, max_retries: int = 3) -> Optional[Dict]:
    """
    Search Google Books API for book information with retry logic.
    
    Args:
        isbn: ISBN number to search for
        title: Book title to search for
        max_retries: Maximum number of retry attempts
        
    Returns:
        Dictionary with book information or None if not found
    """
    # Construct search query
    if isbn and pd.notna(isbn):
        # Clean ISBN - extract first ISBN if multiple are present
        isbn_clean = str(isbn).split(';')[0].strip()
        query = f"isbn:{isbn_clean}"
    elif title and pd.notna(title):
        # Search by title
        query = title
    else:
        return None
    
    # Try multiple times with exponential backoff
    for attempt in range(max_retries):
        try:
            # Make API request
            params = {'q': query, 'maxResults': 1}
            response = requests.get(GOOGLE_BOOKS_API_URL, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Check if we got results
            if 'items' not in data or len(data['items']) == 0:
                return None
            
            # Extract volume info
            volume_info = data['items'][0].get('volumeInfo', {})
            
            # Extract relevant fields
            result = {
                'title': volume_info.get('title'),
                'authors': volume_info.get('authors', []),
                'publisher': volume_info.get('publisher'),
                'categories': volume_info.get('categories', []),
                'isbn': None
            }
            
            # Extract ISBN
            industry_identifiers = volume_info.get('industryIdentifiers', [])
            for identifier in industry_identifiers:
                if identifier.get('type') in ['ISBN_13', 'ISBN_10']:
                    result['isbn'] = identifier.get('identifier')
                    break
            
            return result
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 503 and attempt < max_retries - 1:
                # Service unavailable, retry with exponential backoff
                wait_time = (2 ** attempt) * 0.5
                logger.debug(f"API unavailable, retrying in {wait_time}s...")
                time.sleep(wait_time)
                continue
            else:
                logger.warning(f"API request failed: {e}")
                return None
        except requests.exceptions.RequestException as e:
            logger.warning(f"API request failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error during API call: {e}")
            return None
    
    return None


def fill_missing_values(df: pd.DataFrame, idx: int, total: int) -> None:
    """
    Fill missing values for a single row using Google Books API.
    
    Args:
        df: DataFrame to modify
        idx: Current row index
        total: Total number of rows
    """
    # Check if any values are missing
    has_missing = (
        pd.isna(df.loc[idx, 'Author']) or 
        pd.isna(df.loc[idx, 'ISBN Valid']) or 
        pd.isna(df.loc[idx, 'Publisher']) or 
        pd.isna(df.loc[idx, 'Subjects'])
    )
    
    if not has_missing:
        return
    
    # Log progress every 100 rows
    if idx % 100 == 0:
        logger.info(f"Processing row {idx + 1}/{total}")
    
    # Try to search by ISBN first, then by title
    api_data = None
    if pd.notna(df.loc[idx, 'ISBN Valid']):
        api_data = search_google_books(isbn=df.loc[idx, 'ISBN Valid'])
    
    if api_data is None and pd.notna(df.loc[idx, 'Title']):
        api_data = search_google_books(title=df.loc[idx, 'Title'])
        time.sleep(RATE_LIMIT_DELAY)  # Rate limiting
    
    # If no data found, return
    if api_data is None:
        return
    
    # Fill missing Author
    if pd.isna(df.loc[idx, 'Author']) and api_data['authors']:
        df.loc[idx, 'Author'] = ', '.join(api_data['authors'])
        logger.debug(f"Row {idx}: Filled Author: {df.loc[idx, 'Author']}")
    
    # Fill missing ISBN
    if pd.isna(df.loc[idx, 'ISBN Valid']) and api_data['isbn']:
        df.loc[idx, 'ISBN Valid'] = api_data['isbn']
        logger.debug(f"Row {idx}: Filled ISBN: {df.loc[idx, 'ISBN Valid']}")
    
    # Fill missing Publisher
    if pd.isna(df.loc[idx, 'Publisher']) and api_data['publisher']:
        df.loc[idx, 'Publisher'] = api_data['publisher']
        logger.debug(f"Row {idx}: Filled Publisher: {df.loc[idx, 'Publisher']}")
    
    # Fill missing Subjects
    if pd.isna(df.loc[idx, 'Subjects']) and api_data['categories']:
        df.loc[idx, 'Subjects'] = '; '.join(api_data['categories'])
        logger.debug(f"Row {idx}: Filled Subjects: {df.loc[idx, 'Subjects']}")
    
    # Rate limiting
    time.sleep(RATE_LIMIT_DELAY)


def main():
    """Main function to process the CSV file."""
    input_file = 'kaggle_data/items.csv'
    output_file = 'kaggle_data/items_filled.csv'
    
    logger.info(f"Reading {input_file}...")
    df = pd.read_csv(input_file)
    
    logger.info(f"Total rows: {len(df)}")
    logger.info("Missing values before processing:")
    missing_before = df.isnull().sum()
    logger.info(f"\n{missing_before[missing_before > 0]}")
    
    # Process each row
    logger.info("\nStarting to fill missing values using Google Books API...")
    logger.info("This may take a while depending on the number of missing values...")
    
    total_rows = len(df)
    for idx in range(len(df)):
        fill_missing_values(df, idx, total_rows)
    
    # Report results
    logger.info("\nMissing values after processing:")
    missing_after = df.isnull().sum()
    logger.info(f"\n{missing_after[missing_after > 0]}")
    
    logger.info("\nValues filled:")
    for col in ['Author', 'ISBN Valid', 'Publisher', 'Subjects']:
        filled = missing_before[col] - missing_after[col]
        if filled > 0:
            logger.info(f"  {col}: {filled} values filled")
    
    # Save the result
    logger.info(f"\nSaving results to {output_file}...")
    df.to_csv(output_file, index=False)
    logger.info("Done!")


if __name__ == "__main__":
    main()
