from django.core.management.base import BaseCommand

from api.models import KBEntry

C = KBEntry.Category

ENTRIES = [
    (C.DATABASE, 'What is select_related in Django ORM?',
     'select_related performs a SQL JOIN and fetches related ForeignKey and OneToOne objects in the same query, which avoids the N+1 query problem.'),
    (C.DATABASE, 'How to use select_related with multiple foreign keys?',
     "Pass each relation name, for example Order.objects.select_related('customer', 'product'). Use double underscores to follow deeper relations."),
    (C.DATABASE, 'What is the difference between select_related and prefetch_related?',
     'select_related uses a JOIN for single-valued relations. prefetch_related runs a second query and joins in Python, so it suits ManyToMany and reverse ForeignKey relations.'),
    (C.DATABASE, 'How does transaction.atomic() work?',
     'transaction.atomic() wraps a block of code in a database transaction. If an exception leaves the block, every change made inside it is rolled back.'),
    (C.DATABASE, 'When should I add a database index?',
     'Add an index to columns that you often filter, join or sort on. Each index speeds up reads but slows down writes and uses disk space.'),
    (C.FRAMEWORK, 'When should I use Q objects?',
     'Use Q objects when a Django filter needs OR, NOT or grouped conditions, for example Q(question__icontains=term) | Q(answer__icontains=term).'),
    (C.FRAMEWORK, 'What are signals in Django?',
     'Signals let one part of a Django project react to events elsewhere. post_save, for example, runs after a model instance is saved.'),
    (C.FRAMEWORK, 'What is a serializer in Django REST Framework?',
     'A serializer validates incoming request data and converts model instances into JSON-ready Python data for an API response.'),
    (C.API, 'What is a JWT token?',
     'A JWT is a signed token that carries claims such as a user id and an expiry time. The server verifies the signature, so it needs no session storage.'),
    (C.API, 'How does JWT authentication work in a REST API?',
     'The client logs in, receives an access token and sends it in the Authorization header as a Bearer token. The API verifies it on every request.'),
    (C.API, 'What is the difference between a 401 and a 403 response?',
     'A 401 means the API does not know who you are. A 403 means it knows who you are but you do not have permission.'),
    (C.API, 'What is an API key used for?',
     'An API key is a credential issued by the server that identifies the calling application, so its usage can be tracked and limited.'),
    (C.CLOUD, 'What is Docker used for?',
     'Docker packages an application with its dependencies into a container, so it runs the same way on a laptop, in CI and in the cloud.'),
    (C.CLOUD, 'What is the difference between horizontal and vertical scaling?',
     'Horizontal scaling adds more servers behind a load balancer. Vertical scaling gives one server more CPU or memory.'),
    (C.GENERAL, 'Why should credentials be stored in a .env file?',
     'A .env file keeps passwords and secret keys out of source code. Add it to .gitignore so the credentials are never committed.'),
]


class Command(BaseCommand):
    help = 'Seed the knowledge base. Safe to run more than once.'

    def handle(self, *args, **options):
        created_count = 0
        for category, question, answer in ENTRIES:
            _, created = KBEntry.objects.update_or_create(
                question=question,
                defaults={'answer': answer, 'category': category},
            )
            created_count += created
        self.stdout.write(self.style.SUCCESS(
            f'Added {created_count} entries. '
            f'The knowledge base now has {KBEntry.objects.count()}.'
        ))
