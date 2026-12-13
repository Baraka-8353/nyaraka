import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from documents.models import Category

DEFAULT_CATEGORIES = [
    ("Sheria na Kanuni", "sheria, kanuni, sheria ndogo, act, regulation, bunge, muswada, tangazo la serikali",
     "Sheria, kanuni na miswada"),
    ("Fedha na Bajeti", "bajeti, fedha, hesabu, mapato, matumizi, ukaguzi, budget, audit, finance, malipo",
     "Bajeti, ripoti za fedha na ukaguzi"),
    ("Rasilimali Watu", "ajira, mfanyakazi, watumishi, mshahara, likizo, utumishi, recruitment, hr, mafunzo",
     "Ajira, utumishi na mafunzo"),
    ("Mikataba", "mkataba, zabuni, tender, contract, agreement, mkandarasi, manunuzi, procurement",
     "Mikataba, zabuni na manunuzi"),
    ("Barua na Mawasiliano", "barua, kumbukumbu, mawasiliano, memo, tangazo, ombi, letter, circular, waraka",
     "Barua rasmi, nyaraka na matangazo"),
    ("Ripoti na Tafiti", "ripoti, taarifa, utafiti, tathmini, report, survey, research, takwimu",
     "Ripoti za utendaji na tafiti"),
    ("Sera na Miongozo", "sera, mwongozo, mkakati, mpango, policy, strategy, guideline, dira",
     "Sera, mikakati na miongozo"),
    ("Ardhi na Mipango Miji", "ardhi, kiwanja, hati miliki, upimaji, mipango miji, land, plot, title deed",
     "Ardhi, hati na mipango miji"),
    ("Afya", "afya, hospitali, zahanati, mgonjwa, chanjo, dawa, health, clinic",
     "Huduma za afya"),
    ("Elimu", "elimu, shule, mwalimu, mwanafunzi, mtaala, chuo, education, curriculum",
     "Elimu na mitaala"),
]


class Command(BaseCommand):
    help = "Huunda makundi ya msingi ya nyaraka na (hiari) akaunti ya msimamizi kutoka environment."

    def handle(self, *args, **opts):
        created = 0
        for name, keywords, desc in DEFAULT_CATEGORIES:
            _, was_created = Category.objects.get_or_create(
                name=name, defaults={"keywords": keywords, "description": desc})
            created += was_created
        self.stdout.write(f"Makundi mapya: {created}")

        username = os.environ.get("ADMIN_USERNAME")
        password = os.environ.get("ADMIN_PASSWORD")
        if username and password:
            User = get_user_model()
            user, was_created = User.objects.get_or_create(
                username=username,
                defaults={"is_staff": True, "is_superuser": True,
                          "email": os.environ.get("ADMIN_EMAIL", "")})
            if was_created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f"Msimamizi «{username}» ameundwa."))
            else:
                self.stdout.write(f"Msimamizi «{username}» tayari yupo.")
