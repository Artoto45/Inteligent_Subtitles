import pytest
import sqlite3

def test_session_creation(mock_db):
    session_id = "test_sess_001"
    mock_db.create_session(session_id)
    
    conn = mock_db.get_connection()
    c = conn.cursor()
    c.execute("SELECT session_id, outcome FROM sessions WHERE session_id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    
    assert row is not None
    assert row[0] == session_id

def test_insert_transcript(mock_db):
    session_id = "test_sess_002"
    mock_db.create_session(session_id)
    
    mock_db.insert_transcript(
        session_id=session_id,
        text="Hello world",
        confidence=0.95,
        speaker="client",
        phase="INTRO"
    )
    
    conn = mock_db.get_connection()
    c = conn.cursor()
    c.execute("SELECT text, confidence, speaker FROM transcripts WHERE session_id=?", (session_id,)) 
    # Note: user_speaker field name depends on schema version, keeping it generic if possible using index or correct name
    # Checked database.py: column is 'speaker' in line 58 and line 71 migration.
    c.execute("SELECT text, confidence, speaker FROM transcripts WHERE session_id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    
    assert row is not None
    assert row[0] == "Hello world"
    assert row[1] == 0.95
    assert row[2] == "client"

def test_session_stats(mock_db):
    session_id = "test_sess_003"
    mock_db.create_session(session_id)
    
    mock_db.insert_transcript(session_id, "T1", 0.8)
    mock_db.insert_transcript(session_id, "T2", 0.9)
    
    stats = mock_db.get_session_stats(session_id)
    assert stats["total_phrases"] == 2
    assert stats["avg_confidence"] == pytest.approx(0.85)

def test_end_session(mock_db):
    session_id = "test_sess_004"
    mock_db.create_session(session_id)
    mock_db.insert_transcript(session_id, "T1", 1.0)
    
    mock_db.end_session(session_id)
    
    conn = mock_db.get_connection()
    c = conn.cursor()
    c.execute("SELECT end_time, avg_confidence FROM sessions WHERE session_id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    
    assert row[0] is not None # End time set
    assert row[1] == 1.0
