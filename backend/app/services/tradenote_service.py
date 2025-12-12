from datetime import datetime
from app.models import TradeNote, Order
from app.extensions import db


def add_or_update_tradenote(user_id, order_id, data):
    tradenote = TradeNote.query.filter_by(
        user_id=user_id, order_id=order_id).first()

    if tradenote:
        # Update existing tradenote
        tradenote.entry_reason = data.get('entry_reason',
                                         tradenote.entry_reason)
        tradenote.exit_reason = data.get('exit_reason',
                                         tradenote.exit_reason)
        tradenote.strategy_used = data.get('strategy_used',
                                          tradenote.strategy_used)
        tradenote.emotion_tags = data.get('emotion_tags',
                                           tradenote.emotion_tags)
        tradenote.rating = data.get('rating', tradenote.rating)
        tradenote.notes = data.get('notes', tradenote.notes)
    else:
        # Create new tradenote
        tradenote = TradeNote(
            user_id=user_id,
            order_id=order_id,
            entry_reason=data.get('entry_reason'),
            exit_reason=data.get('exit_reason'),
            strategy_used=data.get('strategy_used'),
            emotion_tags=data.get('emotion_tags'),
            rating=data.get('rating'),
            notes=data.get('notes')
        )
        db.session.add(tradenote)

    db.session.commit()
    return tradenote


def get_journal_entries(user_id, filters):
    query = TradeNote.query.filter_by(user_id=user_id)

    if filters.get('symbol'):
        query = query.join(Order).filter(Order.symbol == filters['symbol'])
    if filters.get('strategy'):
        query = query.filter(TradeNote.strategy_used == filters['strategy'])
    if filters.get('emotion'):
        query = query.filter(TradeNote.emotion_tags.contains(
            filters['emotion']))
    if filters.get('start_date'):
        start_date = datetime.strptime(filters['start_date'], '%Y-%m-%d')
        query = query.filter(TradeNote.created_at >= start_date)
    if filters.get('end_date'):
        end_date = datetime.strptime(filters['end_date'], '%Y-%m-%d')
        query = query.filter(TradeNote.created_at <= end_date)

    return query.all()


def get_tradenote_by_order_id(user_id, order_id):
    return TradeNote.query.filter_by(user_id=user_id, order_id=order_id).first()


def get_trade_note(user_id, order_id):
    """Get trade note for a specific order"""
    return TradeNote.query.filter_by(user_id=user_id, order_id=order_id).first()


def create_or_update_trade_note(user_id, order_id, **kwargs):
    """Create or update trade note with individual parameters"""
    tradenote = TradeNote.query.filter_by(user_id=user_id, order_id=order_id).first()

    if tradenote:
        # Update existing tradenote
        for key, value in kwargs.items():
            if value is not None:
                setattr(tradenote, key, value)
    else:
        # Create new tradenote
        tradenote = TradeNote(
            user_id=user_id,
            order_id=order_id,
            **{k: v for k, v in kwargs.items() if v is not None}
        )
        db.session.add(tradenote)

    db.session.commit()
    return tradenote


def get_journal_entries_with_filters(user_id, **filters):
    """Get journal entries with various filters"""
    query = TradeNote.query.filter_by(user_id=user_id)
    
    if filters.get('symbol'):
        query = query.join(Order).filter(Order.symbol == filters['symbol'])
    if filters.get('strategy'):
        query = query.filter(TradeNote.strategy_used == filters['strategy'])
    if filters.get('emotion'):
        query = query.filter(TradeNote.emotion_tags.contains(filters['emotion']))
    if filters.get('start_date'):
        start_date = datetime.strptime(filters['start_date'], '%Y-%m-%d')
        query = query.filter(TradeNote.created_at >= start_date)
    if filters.get('end_date'):
        end_date = datetime.strptime(filters['end_date'], '%Y-%m-%d')
        query = query.filter(TradeNote.created_at <= end_date)
    if filters.get('min_rating'):
        query = query.filter(TradeNote.rating >= int(filters['min_rating']))

    return query.order_by(TradeNote.created_at.desc()).all()


def get_journal_statistics(user_id):
    """Get comprehensive journal statistics and analysis"""
    from sqlalchemy import func, case
    
    # Get all trade notes for the user
    notes = TradeNote.query.filter_by(user_id=user_id).all()
    
    if not notes:
        return {
            'total_entries': 0,
            'average_rating': 0,
            'strategy_stats': {},
            'emotion_stats': {},
            'rating_distribution': {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        }
    
    # Basic statistics
    total_entries = len(notes)
    
    # Average rating
    ratings = [note.rating for note in notes if note.rating]
    average_rating = sum(ratings) / len(ratings) if ratings else 0
    
    # Strategy statistics
    strategy_stats = {}
    for note in notes:
        if note.strategy_used:
            strategy_stats[note.strategy_used] = strategy_stats.get(note.strategy_used, 0) + 1
    
    # Emotion analysis
    emotion_stats = {}
    for note in notes:
        if note.emotion_tags:
            emotions = [e.strip() for e in note.emotion_tags.split(',')]
            for emotion in emotions:
                emotion_stats[emotion] = emotion_stats.get(emotion, 0) + 1
    
    # Rating distribution
    rating_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for note in notes:
        if note.rating and 1 <= note.rating <= 5:
            rating_distribution[note.rating] += 1
    
    # Most common strategies (top 3)
    top_strategies = sorted(strategy_stats.items(), key=lambda x: x[1], reverse=True)[:3]
    
    # Most common emotions (top 5)
    top_emotions = sorted(emotion_stats.items(), key=lambda x: x[1], reverse=True)[:5]
    
    return {
        'total_entries': total_entries,
        'average_rating': round(average_rating, 2),
        'strategy_stats': strategy_stats,
        'emotion_stats': emotion_stats,
        'rating_distribution': rating_distribution,
        'top_strategies': top_strategies,
        'top_emotions': top_emotions,
        'recent_entries': [note.to_dict() for note in notes[:5]]  # Last 5 entries
    }

