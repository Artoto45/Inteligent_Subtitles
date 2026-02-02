# src/ai/pattern_discovery.py
# v12.4: Emergent Learning - Pattern Discovery Module
"""
This module analyzes unmatched client phrases and discovers potential new patterns.
It enables the system to learn emergently, not just from predefined rules.
"""

import sqlite3
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import json
import os

# Centralized DB path from main database module
import database

RULES_FILE = "src/ai/live_rebuttal_rules.json"

class PatternDiscovery:
    def __init__(self, min_cluster_size=3, similarity_threshold=0.6):
        """
        Args:
            min_cluster_size: Minimum phrases needed to suggest a pattern
            similarity_threshold: 0-1, how similar phrases must be to cluster
        """
        self.min_cluster_size = min_cluster_size
        self.similarity_threshold = similarity_threshold
        
    def _get_conn(self):
        return sqlite3.connect(database.get_db_file(), check_same_thread=False)
    
    def _normalize(self, text: str) -> str:
        """Normalize text for comparison."""
        text = text.lower().strip()
        # Remove punctuation
        text = re.sub(r'[^\w\s]', '', text)
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        return text
    
    def _similarity(self, a: str, b: str) -> float:
        """Calculate similarity ratio between two strings."""
        return SequenceMatcher(None, a, b).ratio()
    
    def get_unmatched_phrases(self, limit=500) -> list:
        """
        Get client phrases that didn't trigger any suggestion.
        These are candidates for pattern discovery.
        """
        conn = self._get_conn()
        c = conn.cursor()
        
        # Phrases from client speaker with no suggestion
        c.execute("""
            SELECT text FROM transcripts 
            WHERE speaker = 'client' 
            AND (suggestion IS NULL OR suggestion = '')
            AND text IS NOT NULL
            AND LENGTH(text) > 5
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))
        
        rows = c.fetchall()
        conn.close()
        
        return [r[0] for r in rows]
    
    def cluster_phrases(self, phrases: list) -> dict:
        """
        Group similar phrases into clusters.
        Returns: {cluster_key: [list of similar phrases]}
        """
        if not phrases:
            return {}
        
        # Normalize all phrases
        normalized = [(p, self._normalize(p)) for p in phrases]
        
        clusters = defaultdict(list)
        assigned = set()
        
        for i, (orig_a, norm_a) in enumerate(normalized):
            if i in assigned:
                continue
                
            # Start new cluster with this phrase
            cluster_key = norm_a[:30]  # Use first 30 chars as key
            clusters[cluster_key].append(orig_a)
            assigned.add(i)
            
            # Find similar phrases
            for j, (orig_b, norm_b) in enumerate(normalized):
                if j in assigned:
                    continue
                    
                sim = self._similarity(norm_a, norm_b)
                if sim >= self.similarity_threshold:
                    clusters[cluster_key].append(orig_b)
                    assigned.add(j)
        
        return dict(clusters)
    
    def discover_patterns(self) -> list:
        """
        Main discovery function.
        Returns list of discovered pattern suggestions.
        """
        # 1. Get unmatched phrases
        phrases = self.get_unmatched_phrases()
        
        if len(phrases) < self.min_cluster_size:
            return []
        
        # 2. Cluster them
        clusters = self.cluster_phrases(phrases)
        
        # 3. Filter by minimum size
        significant = {k: v for k, v in clusters.items() 
                      if len(v) >= self.min_cluster_size}
        
        # 4. Generate pattern suggestions
        suggestions = []
        for cluster_key, examples in significant.items():
            # Find common words across examples
            word_freq = Counter()
            for phrase in examples:
                words = self._normalize(phrase).split()
                word_freq.update(words)
            
            # Most common words (excluding stopwords)
            stopwords = {'i', 'a', 'the', 'is', 'it', 'to', 'you', 'me', 'and', 'or', 'but', 'in', 'on', 'at', 'for', 'of', 'this', 'that', 'with'}
            common = [w for w, c in word_freq.most_common(10) 
                     if w not in stopwords and len(w) > 2]
            
            if common:
                # Generate regex pattern suggestion
                pattern_words = common[:3]
                suggested_pattern = ".*" + ".*".join(pattern_words) + ".*"
                
                suggestions.append({
                    "pattern_suggestion": suggested_pattern,
                    "keywords": common[:5],
                    "example_phrases": examples[:5],
                    "frequency": len(examples),
                    "confidence": min(1.0, len(examples) / 10)  # More examples = higher confidence
                })
        
        # Sort by frequency
        suggestions.sort(key=lambda x: x["frequency"], reverse=True)
        
        return suggestions
    
    def get_discovery_report(self) -> dict:
        """
        Generate a full discovery report.
        """
        patterns = self.discover_patterns()
        
        return {
            "discovered_patterns": len(patterns),
            "patterns": patterns[:10],  # Top 10
            "recommendation": "Review these patterns and add valuable ones to live_rebuttal_rules.json"
        }
    
    def print_report(self):
        """Print a human-readable report to stderr."""
        report = self.get_discovery_report()
        
        print("\n" + "="*60, file=sys.stderr)
        print("🌱 EMERGENT PATTERN DISCOVERY REPORT", file=sys.stderr)
        print("="*60, file=sys.stderr)
        print(f"Discovered Patterns: {report['discovered_patterns']}", file=sys.stderr)
        print("-"*60, file=sys.stderr)
        
        for i, p in enumerate(report['patterns'], 1):
            print(f"\n📌 Pattern #{i} (freq: {p['frequency']})", file=sys.stderr)
            print(f"   Keywords: {', '.join(p['keywords'])}", file=sys.stderr)
            print(f"   Suggested Regex: {p['pattern_suggestion']}", file=sys.stderr)
            print(f"   Examples:", file=sys.stderr)
            for ex in p['example_phrases'][:3]:
                print(f"      - \"{ex[:60]}...\"" if len(ex) > 60 else f"      - \"{ex}\"", file=sys.stderr)
        
        print("\n" + "="*60, file=sys.stderr)

    # ============================================================
    # AGENT BEST PRACTICES DISCOVERY (v12.4)
    # ============================================================
    
    def get_agent_phrases(self, limit=500) -> list:
        """Get agent (user) phrases from the database."""
        conn = self._get_conn()
        c = conn.cursor()
        
        c.execute("""
            SELECT t.text, t.session_id, t.sentiment
            FROM transcripts t
            WHERE t.speaker = 'agent' 
            AND t.text IS NOT NULL
            AND LENGTH(t.text) > 10
            ORDER BY t.timestamp DESC
            LIMIT ?
        """, (limit,))
        
        rows = c.fetchall()
        conn.close()
        
        return rows  # (text, session_id, sentiment)
    
    def get_successful_sessions(self) -> set:
        """Get session IDs that had positive outcomes (transfers, sales)."""
        conn = self._get_conn()
        c = conn.cursor()
        
        # Sessions with positive sentiment overall
        c.execute("""
            SELECT DISTINCT session_id FROM transcripts 
            WHERE sentiment = 'positive' AND speaker = 'client'
        """)
        positive_sessions = set(r[0] for r in c.fetchall())
        
        # Sessions with logged transfers (from feedback_logs)
        c.execute("""
            SELECT DISTINCT session_id FROM feedback_logs 
            WHERE vote = 1
        """)
        transfer_sessions = set(r[0] for r in c.fetchall())
        
        conn.close()
        
        return positive_sessions.union(transfer_sessions)
    
    def discover_agent_best_practices(self) -> dict:
        """
        Analyze agent speech patterns and correlate with successful outcomes.
        Returns report of what the agent says that works.
        """
        # 1. Get agent phrases
        agent_data = self.get_agent_phrases()
        
        if len(agent_data) < 5:
            return {"success_phrases": [], "patterns": [], "insights": []}
        
        # 2. Get successful sessions
        successful = self.get_successful_sessions()
        
        # 3. Split agent phrases by outcome
        success_phrases = [row[0] for row in agent_data if row[1] in successful]
        all_phrases = [row[0] for row in agent_data]
        
        # 4. Find common patterns in successful calls
        success_patterns = self.cluster_phrases(success_phrases) if success_phrases else {}
        
        # 5. Extract keywords from successful patterns
        success_keywords = Counter()
        for cluster_key, examples in success_patterns.items():
            if len(examples) >= 2:
                for phrase in examples:
                    words = self._normalize(phrase).split()
                    stopwords = {'i', 'a', 'the', 'is', 'it', 'to', 'you', 'me', 'and', 'or', 'but', 'in', 'on', 'at', 'for', 'of', 'this', 'that', 'with', 'im', 'am', 'just', 'so', 'we', 'your', 'my'}
                    success_keywords.update(w for w in words if w not in stopwords and len(w) > 2)
        
        # 6. Identify top phrases
        best_practices = []
        for cluster_key, examples in success_patterns.items():
            if len(examples) >= 2:
                best_practices.append({
                    "phrase_template": examples[0][:100],
                    "frequency": len(examples),
                    "examples": examples[:3]
                })
        
        best_practices.sort(key=lambda x: x['frequency'], reverse=True)
        
        # 7. Generate insights
        insights = []
        top_words = [w for w, c in success_keywords.most_common(10)]
        if top_words:
            insights.append(f"Words that appear in successful calls: {', '.join(top_words)}")
        if len(successful) > 0:
            insights.append(f"Analyzed {len(successful)} successful sessions.")
        
        return {
            "success_rate": len(success_phrases) / len(all_phrases) * 100 if all_phrases else 0,
            "total_agent_phrases": len(all_phrases),
            "successful_phrases": len(success_phrases),
            "best_practices": best_practices[:10],
            "top_keywords": top_words,
            "insights": insights
        }
    
    def print_best_practices_report(self):
        """Print agent best practices report."""
        report = self.discover_agent_best_practices()
        
        print("\n" + "="*60, file=sys.stderr)
        print("🎯 AGENT BEST PRACTICES REPORT", file=sys.stderr)
        print("="*60, file=sys.stderr)
        print(f"Total Agent Phrases Analyzed: {report['total_agent_phrases']}", file=sys.stderr)
        print(f"Phrases in Successful Calls: {report['successful_phrases']}", file=sys.stderr)
        print(f"Success Correlation Rate: {report['success_rate']:.1f}%", file=sys.stderr)
        print("-"*60, file=sys.stderr)
        
        if report['top_keywords']:
            print(f"\n🔑 Top Success Keywords: {', '.join(report['top_keywords'])}", file=sys.stderr)
        
        if report['best_practices']:
            print("\n📌 Phrases That Work:", file=sys.stderr)
            for i, bp in enumerate(report['best_practices'][:5], 1):
                print(f"   {i}. \"{bp['phrase_template'][:70]}...\" (used {bp['frequency']}×)", file=sys.stderr)
        
        if report['insights']:
            print("\n💡 Insights:", file=sys.stderr)
            for insight in report['insights']:
                print(f"   • {insight}", file=sys.stderr)
        
        print("\n" + "="*60, file=sys.stderr)


# CLI Entry Point
if __name__ == "__main__":
    import sys
    discovery = PatternDiscovery()
    
    if len(sys.argv) > 1 and sys.argv[1] == "--agent":
        discovery.print_best_practices_report()
    else:
        discovery.print_report()
        print("\n💡 Tip: Run with --agent flag for agent best practices report", file=sys.stderr)
