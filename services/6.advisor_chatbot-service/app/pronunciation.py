"""Spoken forms for interview audio only. Keep code identifiers intact."""
import re


SPOKEN_FORMS = {
    term: ' '.join(term) for term in (
        'API', 'JWT', 'SQL', 'HTTP', 'HTTPS', 'HTML', 'CSS', 'UI', 'UX', 'SDK', 'AWS',
        'URL', 'TCP', 'IP', 'DNS', 'ORM', 'AI', 'ML', 'LLM', 'CV',
    )
}
SPOKEN_FORMS.update({
    'Node.js': 'Node J S', 'React.js': 'React J S', 'Vue.js': 'Vue J S', 'Next.js': 'Next J S',
    'NestJS': 'Nest J S', 'Express.js': 'Express J S', 'JavaScript': 'Java Script',
    'TypeScript': 'Type Script', 'GitHub': 'Git Hub', 'RabbitMQ': 'Rabbit M Q',
    'MySQL': 'My S Q L', 'PostgreSQL': 'Postgres Q L', 'NoSQL': 'No S Q L',
    'MongoDB': 'Mongo D B', 'CI/CD': 'C I C D', 'C#': 'C sharp', 'C++': 'C plus plus',
    '.NET': 'dot net', 'REST API': 'rest A P I', 'GraphQL': 'Graph Q L',
})
_TERMS = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, sorted(SPOKEN_FORMS, key=len, reverse=True))) + r')(?!\w)')


def speech_part(text: str, language: str, model: str) -> dict:
    transcript = _TERMS.sub(lambda match: SPOKEN_FORMS[match[0]], text)
    if not model.startswith('gemini-3.8-'):
        return {'text': transcript}
    style = ('Natural English technical interviewer.' if language == 'en' else
             'Natural Vietnamese technical interviewer. Switch smoothly to native English pronunciation '
             'for English words and technology names, then resume Vietnamese.')
    style += ' Use English letter names for spaced initials. Keep a clear, conversational pace.'
    return {'text': transcript, 'speechMetadata': {'style': style}}
