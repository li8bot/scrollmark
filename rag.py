# RAG Pipeline for Content Categorization and Ground Truth Generation
# Advanced retrieval-augmented generation system for social media content analysis

import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import LatentDirichletAllocation
import re
from collections import defaultdict, Counter
import json
from datetime import datetime
import pickle

class RAGPipeline:
    """
    Retrieval-Augmented Generation Pipeline for content categorization
    and ground truth generation in social media analysis
    """
    
    def __init__(self, data_path=None, data_df=None):
        """Initialize RAG pipeline with data"""
        if data_df is not None:
            self.data = data_df
        else:
            self.data = pd.read_csv(data_path)
            self.data['timestamp'] = pd.to_datetime(self.data['timestamp'], format="mixed")
        
        self.vectorizer = None
        self.tfidf_matrix = None
        self.categories = {}
        self.ground_truth = {}
        self.topic_model = None
        self.knowledge_base = {}
        
    def preprocess_text(self, text):
        """Advanced text preprocessing for RAG"""
        if pd.isna(text) or text == '':
            return ''
        
        # Convert to lowercase
        text = text.lower()
        
        # Remove URLs, mentions, hashtags for processing
        text = re.sub(r'http\S+|www\S+|@\w+|#\w+', '', text)
        
        # Remove excessive punctuation
        text = re.sub(r'[^\w\s]', ' ', text)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        return text
    
    def build_knowledge_base(self):
        """Build comprehensive knowledge base from content"""
        print("🧠 Building knowledge base...")
        
        # Combine all text content
        combined_text = (
            self.data['media_caption'].fillna('') + ' ' + 
            self.data['comment_text'].fillna('')
        )
        
        # Preprocess text
        processed_text = combined_text.apply(self.preprocess_text)
        
        # Create TF-IDF vectors
        self.vectorizer = TfidfVectorizer(
            max_features=500,
            stop_words='english',
            ngram_range=(1, 3),
            min_df=2,
            max_df=0.95
        )
        
        self.tfidf_matrix = self.vectorizer.fit_transform(processed_text)
        
        # Topic modeling for better categorization
        self.topic_model = LatentDirichletAllocation(
            n_components=10,
            random_state=42,
            max_iter=10
        )
        
        topic_distributions = self.topic_model.fit_transform(self.tfidf_matrix)
        
        # Build knowledge base structure
        self.knowledge_base = {
            'documents': processed_text.tolist(),
            'tfidf_vectors': self.tfidf_matrix,
            'topic_distributions': topic_distributions,
            'feature_names': self.vectorizer.get_feature_names_out(),
            'categories': self._extract_categories(),
            'metadata': {
                'total_documents': len(processed_text),
                'vocabulary_size': len(self.vectorizer.get_feature_names_out()),
                'topics': self._get_topic_keywords()
            }
        }
        
        print(f"✅ Knowledge base built with {len(processed_text)} documents")
        return self
    
    def _extract_categories(self):
        """Extract content categories based on patterns and topics"""
        categories = {
            'product_reviews': {
                'keywords': ['love', 'good', 'great', 'amazing', 'recommend', 'best', 'perfect'],
                'patterns': [r'\b(love|good|great|amazing)\b'],
                'description': 'Positive product reviews and recommendations'
            },
            'questions': {
                'keywords': ['what', 'how', 'when', 'where', 'why', 'which', '?'],
                'patterns': [r'\?', r'\b(what|how|when|where|why|which)\b'],
                'description': 'Questions and inquiries from users'
            },
            'complaints': {
                'keywords': ['bad', 'terrible', 'awful', 'worst', 'hate', 'disappointed'],
                'patterns': [r'\b(bad|terrible|awful|worst|hate)\b'],
                'description': 'Negative feedback and complaints'
            },
            'promotional': {
                'keywords': ['buy', 'sale', 'discount', 'offer', 'deal', 'promo'],
                'patterns': [r'\b(buy|sale|discount|offer|deal|promo)\b'],
                'description': 'Promotional and sales-related content'
            },
            'informational': {
                'keywords': ['ingredients', 'use', 'how to', 'tips', 'benefits'],
                'patterns': [r'\b(ingredients|use|tips|benefits|how to)\b'],
                'description': 'Informational and educational content'
            },
            'personal_stories': {
                'keywords': ['my', 'i', 'me', 'experience', 'story', 'tried'],
                'patterns': [r'\b(my|experience|story|tried)\b'],
                'description': 'Personal experiences and stories'
            }
        }
        return categories
    
    def _get_topic_keywords(self, n_words=5):
        """Extract top keywords for each topic"""
        feature_names = self.vectorizer.get_feature_names_out()
        topics = {}
        
        for topic_idx, topic in enumerate(self.topic_model.components_):
            top_words_idx = topic.argsort()[-n_words:][::-1]
            top_words = [feature_names[i] for i in top_words_idx]
            topics[f'Topic_{topic_idx}'] = top_words
        
        return topics
    
    def retrieve_similar_content(self, query, n_results=5):
        """Retrieve similar content based on query"""
        if self.tfidf_matrix is None:
            raise ValueError("Knowledge base not built. Call build_knowledge_base() first.")
        
        # Vectorize query
        query_processed = self.preprocess_text(query)
        query_vector = self.vectorizer.transform([query_processed])
        
        # Calculate similarities
        similarities = cosine_similarity(query_vector, self.tfidf_matrix).flatten()
        
        # Get top results
        top_indices = similarities.argsort()[-n_results:][::-1]
        
        results = []
        for idx in top_indices:
            results.append({
                'index': idx,
                'similarity': similarities[idx],
                'original_text': self.data.iloc[idx]['comment_text'],
                'media_caption': self.data.iloc[idx]['media_caption'],
                'processed_text': self.knowledge_base['documents'][idx],
                'timestamp': self.data.iloc[idx]['timestamp']
            })
        
        return results
    
    def categorize_content(self, text):
        """Categorize content using RAG approach"""
        if not text or pd.isna(text):
            return 'uncategorized'
        
        text_lower = text.lower()
        category_scores = {}
        
        # Score against each category
        for category, info in self.knowledge_base['categories'].items():
            score = 0
            
            # Keyword matching
            for keyword in info['keywords']:
                if keyword in text_lower:
                    score += 1
            
            # Pattern matching
            for pattern in info['patterns']:
                if re.search(pattern, text_lower):
                    score += 2
            
            category_scores[category] = score
        
        # Return category with highest score, or 'general' if no clear match
        if max(category_scores.values()) > 0:
            return max(category_scores, key=category_scores.get)
        else:
            return 'general'
    
    def generate_ground_truth(self):
        """Generate ground truth labels using RAG pipeline"""
        print("🎯 Generating ground truth labels...")
        
        # Categorize all content
        self.data['rag_category'] = self.data['comment_text'].apply(self.categorize_content)
        
        # Generate quality scores based on multiple factors
        self.data['rag_quality_score'] = self._calculate_rag_quality_score()
        
        # Generate authenticity scores
        self.data['rag_authenticity_score'] = self._calculate_authenticity_score()
        
        # Create comprehensive ground truth
        self.ground_truth = {
            'categories': self.data['rag_category'].value_counts().to_dict(),
            'quality_distribution': self.data['rag_quality_score'].describe().to_dict(),
            'authenticity_distribution': self.data['rag_authenticity_score'].describe().to_dict(),
            'category_quality_matrix': self.data.groupby('rag_category')['rag_quality_score'].mean().to_dict(),
            'temporal_patterns': self._analyze_temporal_patterns(),
            'content_clusters': self._identify_content_clusters()
        }
        
        print(f"✅ Ground truth generated for {len(self.data)} items")
        return self
    
    def _calculate_rag_quality_score(self):
        """Calculate quality score using RAG insights"""
        quality_factors = []
        
        # Length factor
        length_scores = np.clip(self.data['comment_text'].fillna('').str.len() / 100, 0, 1)
        quality_factors.append(length_scores * 0.3)
        
        # Sentiment factor
        from textblob import TextBlob
        sentiment_scores = self.data['comment_text'].fillna('').apply(
            lambda x: max(0, TextBlob(x).sentiment.polarity) if x else 0
        )
        quality_factors.append(sentiment_scores * 0.3)
        
        # Informativeness factor (based on unique words)
        info_scores = self.data['comment_text'].fillna('').apply(
            lambda x: min(1, len(set(x.split())) / 10) if x else 0
        )
        quality_factors.append(info_scores * 0.2)
        
        # Engagement factor (presence of questions, exclamations)
        engagement_scores = self.data['comment_text'].fillna('').apply(
            lambda x: min(1, (x.count('?') + x.count('!')) / 3) if x else 0
        )
        quality_factors.append(engagement_scores * 0.2)
        
        return sum(quality_factors)
    
    def _calculate_authenticity_score(self):
        """Calculate authenticity score using pattern analysis"""
        authenticity_factors = []
        
        # Spam patterns (negative factor)
        spam_patterns = [r'click.*here', r'buy.*now', r'follow.*me', r'check.*bio']
        spam_scores = self.data['comment_text'].fillna('').apply(
            lambda x: 1 - min(1, sum(bool(re.search(p, x.lower())) for p in spam_patterns))
        )
        authenticity_factors.append(spam_scores * 0.4)
        
        # Personal pronouns (positive factor)
        personal_pronouns = ['i', 'me', 'my', 'mine']
        personal_scores = self.data['comment_text'].fillna('').apply(
            lambda x: min(1, sum(x.lower().count(pronoun) for pronoun in personal_pronouns) / 3)
        )
        authenticity_factors.append(personal_scores * 0.3)
        
        # Natural language patterns
        natural_scores = self.data['comment_text'].fillna('').apply(
            lambda x: 1 if x and not re.search(r'(.)\1{3,}', x) else 0  # No excessive repetition
        )
        authenticity_factors.append(natural_scores * 0.3)
        
        return sum(authenticity_factors)
    
    def _analyze_temporal_patterns(self):
        """Analyze temporal patterns in categorized content"""
        temporal_analysis = {}
        
        # Hourly patterns by category
        hourly_patterns = self.data.groupby(['rag_category', self.data['timestamp'].dt.hour]).size().unstack(fill_value=0)
        temporal_analysis['hourly_by_category'] = hourly_patterns.to_dict()
        
        # Daily patterns
        daily_patterns = self.data.groupby(['rag_category', self.data['timestamp'].dt.day_name()]).size().unstack(fill_value=0)
        temporal_analysis['daily_by_category'] = daily_patterns.to_dict()
        
        return temporal_analysis
    
    def _identify_content_clusters(self):
        """Identify content clusters using topic modeling"""
        # Assign dominant topic to each document
        topic_assignments = np.argmax(self.knowledge_base['topic_distributions'], axis=1)
        self.data['topic_cluster'] = topic_assignments
        
        # Analyze clusters
        cluster_analysis = {}
        for topic_id in range(self.topic_model.n_components):
            cluster_data = self.data[self.data['topic_cluster'] == topic_id]
            if len(cluster_data) > 0:
                cluster_analysis[f'Topic_{topic_id}'] = {
                    'size': len(cluster_data),
                    'keywords': self.knowledge_base['metadata']['topics'][f'Topic_{topic_id}'],
                    'avg_quality': cluster_data['rag_quality_score'].mean(),
                    'avg_authenticity': cluster_data['rag_authenticity_score'].mean(),
                    'main_categories': cluster_data['rag_category'].value_counts().head(3).to_dict()
                }
        
        return cluster_analysis
    
    def query_knowledge_base(self, query, category_filter=None, n_results=5):
        """Query the knowledge base with optional category filtering"""
        # Retrieve similar content
        similar_content = self.retrieve_similar_content(query)
        
        # Filter by category if specified
        if category_filter:
            filtered_results = []
            for result in similar_content:
                item_category = self.data.iloc[result['index']]['rag_category']
                if item_category == category_filter:
                    filtered_results.append(result)
            similar_content = filtered_results[:n_results]  # Limit to top 5
        
        return similar_content
    
    def generate_insights(self):
        """Generate comprehensive insights from RAG analysis"""
        insights = {
            'content_distribution': self.ground_truth['categories'],
            'quality_insights': {
                'high_quality_threshold': self.data['rag_quality_score'].quantile(0.8),
                'low_quality_threshold': self.data['rag_quality_score'].quantile(0.2),
                'quality_by_category': self.ground_truth['category_quality_matrix']
            },
            'authenticity_insights': {
                'avg_authenticity': self.data['rag_authenticity_score'].mean(),
                'authenticity_by_category': self.data.groupby('rag_category')['rag_authenticity_score'].mean().to_dict()
            },
            'temporal_insights': self.ground_truth['temporal_patterns'],
            'topic_insights': self.ground_truth['content_clusters']
        }
        
        return insights
    
    def export_ground_truth(self, filepath):
        """Export ground truth data for use in other systems"""
        export_data = {
            'data': self.data.to_dict('records'),
            'ground_truth': self.ground_truth,
            'knowledge_base_metadata': self.knowledge_base['metadata'],
            'export_timestamp': datetime.now().isoformat()
        }
        
        with open(filepath, 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        print(f"✅ Ground truth exported to {filepath}")
    
    def save_model(self, filepath):
        """Save the trained RAG model"""
        model_data = {
            'vectorizer': self.vectorizer,
            'topic_model': self.topic_model,
            'knowledge_base': {
                'categories': self.knowledge_base['categories'],
                'metadata': self.knowledge_base['metadata']
            }
        }
        
        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)
        
        print(f"✅ RAG model saved to {filepath}")
    
    def load_model(self, filepath):
        """Load a pre-trained RAG model"""
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)
        
        self.vectorizer = model_data['vectorizer']
        self.topic_model = model_data['topic_model']
        self.knowledge_base['categories'] = model_data['knowledge_base']['categories']
        self.knowledge_base['metadata'] = model_data['knowledge_base']['metadata']
        
        print(f"✅ RAG model loaded from {filepath}")

# Demonstration and testing functions
def demonstrate_rag_pipeline(data_path='engagements.csv'):
    """Demonstrate the RAG pipeline capabilities"""
    print("🚀 RAG Pipeline Demonstration")
    print("=" * 50)
    
    # Initialize and build pipeline
    rag = RAGPipeline(data_path)
    rag.build_knowledge_base()
    rag.generate_ground_truth()
    
    # Demonstrate querying
    print("\n🔍 Query Examples:")
    
    queries = [
        "love this product amazing quality",
        "how to use this scrub",
        "disappointed with the smell",
        "where can I buy this"
    ]
    
    for query in queries:
        print(f"\nQuery: '{query}'")
        results = rag.query_knowledge_base(query, n_results=3)
        for i, result in enumerate(results[:2], 1):
            print(f"  {i}. Similarity: {result['similarity']:.3f}")
            print(f"     Text: {result['original_text'][:100]}...")
    
    # Show insights
    insights = rag.generate_insights()
    print(f"\n📊 Content Distribution:")
    for category, count in insights['content_distribution'].items():
        print(f"  {category}: {count}")
    
    print(f"\n🎯 Quality Insights:")
    print(f"  High quality threshold: {insights['quality_insights']['high_quality_threshold']:.3f}")
    print(f"  Average authenticity: {insights['authenticity_insights']['avg_authenticity']:.3f}")
    
    # Export results
    rag.export_ground_truth('rag_ground_truth.json')
    rag.save_model('rag_model.pkl')
    
    return rag

# Usage example
if __name__ == "__main__":
    rag_pipeline = demonstrate_rag_pipeline('engagements.csv')
    print("🧠 RAG Pipeline ready! Run: rag_pipeline = demonstrate_rag_pipeline('engagements.csv')")