def test_full_pipeline_flow(mock_db, rebuttal_engine, sentiment_analyzer):
    """
    Simula flujo: Audio -> Text -> Sentiment -> Rebuttal -> DB
    """
    session_id = "integrated_sess_001"
    mock_db.create_session(session_id)
    
    input_text = "El precio es muy caro para mi"
    
    # 1. Sentiment Analysis
    sentiment = sentiment_analyzer.analyze(input_text)
    sentiment_label = sentiment["label"] # "negative" likely
    
    # 2. Rebuttal Engine
    # "muy caro" should trigger "test_price" rule from fixture
    suggestion_data = rebuttal_engine.process(input_text, sentiment=sentiment_label)
    
    assert suggestion_data is not None
    assert suggestion_data["id"] == "test_price"
    
    # 3. Database Log
    mock_db.insert_transcript(
        session_id=session_id,
        text=input_text,
        confidence=0.98,
        sentiment=sentiment_label,
        suggestion=suggestion_data["suggestion"],
        suggestion_id=suggestion_data["id"],
        category=suggestion_data["category"],
        source=suggestion_data["source"]
    )
    
    # 4. Verify DB
    conn = mock_db.get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT text, sentiment, suggestion_id, suggestion_category 
        FROM transcripts 
        WHERE session_id=?
    """, (session_id,))
    row = c.fetchone()
    conn.close()
    
    assert row[0] == input_text
    assert row[2] == "test_price"
    assert row[3] == "objection"
