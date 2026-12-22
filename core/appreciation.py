"""Bilingual appreciation content and stable per-user seasonal assignments."""
import secrets
from .models import SeasonalAppreciation

# Each entry pairs a word with a specific, non-performance-based wish.
WORDS = [
("Joy", "Joie", "May moments of joy brighten your days.", "Que des moments de joie illuminent vos journées."),
("Peace", "Paix", "May you find peace and room to breathe.", "Puissiez-vous trouver la paix et le temps de respirer."),
("Hope", "Espoir", "May hope accompany you through the days ahead.", "Que l’espoir vous accompagne dans les jours à venir."),
("Kindness", "Bienveillance", "May kindness surround you and those dear to you.", "Que la bienveillance vous entoure ainsi que vos proches."),
("Warmth", "Chaleur", "May warmth and friendship find their way to you.", "Que la chaleur et l’amitié vous accompagnent."),
("Courage", "Courage", "May courage meet you whenever you need it.", "Que le courage soit présent lorsque vous en avez besoin."),
("Wonder", "Émerveillement", "May the everyday bring you moments of wonder.", "Que le quotidien vous offre des moments d’émerveillement."),
("Gratitude", "Gratitude", "May gratitude bring light to the moments you treasure.", "Que la gratitude éclaire les moments qui vous sont chers."),
("Harmony", "Harmonie", "May harmony bring ease to your days.", "Que l’harmonie apporte de la douceur à vos journées."),
("Renewal", "Renouveau", "May renewal bring space for what matters to you.", "Que le renouveau fasse place à ce qui compte pour vous."),
("Balance", "Équilibre", "May you find a comfortable balance in the days ahead.", "Puissiez-vous trouver un équilibre apaisant dans les jours à venir."),
("Comfort", "Réconfort", "May comfort be close whenever it is needed.", "Que le réconfort soit proche chaque fois que nécessaire."),
("Light", "Lumière", "May light guide you through every season.", "Que la lumière vous guide en toute saison."),
("Friendship", "Amitié", "May friendship bring you encouragement and smiles.", "Que l’amitié vous apporte encouragement et sourires."),
("Serenity", "Sérénité", "May serenity find a place in your day.", "Que la sérénité trouve sa place dans votre journée."),
("Possibility", "Possibilité", "May new possibilities inspire you at your own pace.", "Que de nouvelles possibilités vous inspirent à votre rythme."),
("Connection", "Lien", "May meaningful connections bring you warmth.", "Que des liens précieux vous apportent de la chaleur."),
("Rest", "Repos", "May you enjoy moments of rest and renewal.", "Puissiez-vous profiter de moments de repos et de renouveau."),
("Inspiration", "Inspiration", "May inspiration visit you in unexpected moments.", "Que l’inspiration vous visite aux moments inattendus."),
("Patience", "Patience", "May patience offer you gentleness along the way.", "Que la patience vous offre de la douceur au fil du chemin."),
("Laughter", "Rire", "May laughter bring a little brightness to your days.", "Que le rire apporte un peu de lumière à vos journées."),
("Care", "Attention", "May care and consideration surround you.", "Que l’attention et la considération vous entourent."),
("Belonging", "Appartenance", "May you always feel welcome and included.", "Puissiez-vous toujours vous sentir accueilli et inclus."),
("Trust", "Confiance", "May trust grow in the connections you value.", "Que la confiance grandisse dans les liens qui vous sont précieux."),
("Generosity", "Générosité", "May generosity return to you in many forms.", "Que la générosité vous revienne sous de nombreuses formes."),
("Clarity", "Clarté", "May clarity make the path ahead feel lighter.", "Que la clarté rende le chemin à venir plus léger."),
("Discovery", "Découverte", "May discovery bring fresh perspectives to your days.", "Que la découverte apporte de nouvelles perspectives à vos journées."),
("Gentleness", "Douceur", "May you find gentleness in the moments ahead.", "Puissiez-vous trouver de la douceur dans les moments à venir."),
("Togetherness", "Union", "May shared moments bring warmth to you and your loved ones.", "Que les moments partagés apportent de la chaleur à vous et à vos proches."),
("Optimism", "Optimisme", "May optimism open the door to brighter possibilities.", "Que l’optimisme ouvre la porte à de belles possibilités."),
]


# New Year words and wishes are deliberately separate from Christmas appreciation.
NEW_YEAR_WORDS = [
("Boldness", "Audace", "May you explore new ideas with courage and curiosity.", "Puissiez-vous explorer de nouvelles idées avec courage et curiosité."),
("Ambition", "Ambition", "May your ambitions guide goals that matter to you.", "Que vos ambitions éclairent les objectifs qui vous tiennent à cœur."),
("Confidence", "Confiance", "May confidence grow as you take each next step.", "Que la confiance grandisse à chacun de vos prochains pas."),
("Courage", "Courage", "May courage help you approach unfamiliar opportunities.", "Que le courage vous aide à aborder de nouvelles possibilités."),
("Growth", "Croissance", "May you find room to learn and grow at your own pace.", "Puissiez-vous trouver de l’espace pour apprendre et grandir à votre rythme."),
("Innovation", "Innovation", "May fresh ideas inspire thoughtful possibilities.", "Que de nouvelles idées inspirent de belles possibilités."),
("Discipline", "Discipline", "May steady habits support the goals you choose.", "Que des habitudes régulières soutiennent les objectifs que vous choisissez."),
("Opportunity", "Opportunité", "May you notice opportunities to learn and contribute.", "Puissiez-vous découvrir des occasions d’apprendre et de contribuer."),
("Resilience", "Résilience", "May resilience support you through changes and challenges.", "Que la résilience vous accompagne face aux changements et aux défis."),
("Determination", "Détermination", "May determination help you continue toward what matters.", "Que la détermination vous aide à avancer vers ce qui compte."),
("Fulfilment", "Épanouissement", "May your days include time for the things that fulfil you.", "Que vos journées laissent place à ce qui vous épanouit."),
("Achievement", "Réussite", "May you define success in ways that are meaningful to you.", "Puissiez-vous définir la réussite d’une manière qui a du sens pour vous."),
("Learning", "Apprentissage", "May each new lesson open a useful perspective.", "Que chaque nouvel apprentissage ouvre une perspective utile."),
("Creativity", "Créativité", "May creativity help you see familiar things differently.", "Que la créativité vous aide à voir les choses sous un nouveau jour."),
("Clarity", "Clarté", "May clarity help you choose your next steps with care.", "Que la clarté vous aide à choisir vos prochaines étapes avec soin."),
("Initiative", "Initiative", "May you feel encouraged to begin ideas that matter to you.", "Puissiez-vous vous sentir encouragé à lancer les idées qui comptent pour vous."),
("Focus", "Concentration", "May focus give you space to work on your priorities.", "Que la concentration vous donne l’espace nécessaire pour vos priorités."),
("Curiosity", "Curiosité", "May curiosity keep new paths open for discovery.", "Que la curiosité garde ouverts de nouveaux chemins de découverte."),
("Progress", "Progrès", "May every small step remind you that progress takes many forms.", "Que chaque petit pas vous rappelle que le progrès prend plusieurs formes."),
("Purpose", "Sens", "May a sense of purpose guide your choices this year.", "Qu’un sentiment de sens guide vos choix cette année."),
("Adaptability", "Adaptabilité", "May flexibility help you meet change with confidence.", "Que la souplesse vous aide à accueillir le changement avec confiance."),
("Vision", "Vision", "May your vision of the future inspire achievable steps.", "Que votre vision de l’avenir inspire des étapes réalisables."),
("Patience", "Patience", "May patience give your plans the time they need.", "Que la patience donne à vos projets le temps nécessaire."),
("Balance", "Équilibre", "May balance leave room for both effort and rest.", "Que l’équilibre laisse une place à l’effort comme au repos."),
("Possibility", "Possibilité", "May new possibilities invite you to keep exploring.", "Que de nouvelles possibilités vous invitent à poursuivre vos découvertes."),
("Collaboration", "Collaboration", "May shared ideas create opportunities to learn together.", "Que les idées partagées créent des occasions d’apprendre ensemble."),
("Perspective", "Perspective", "May a fresh perspective make challenges feel more manageable.", "Qu’un regard nouveau rende les défis plus accessibles."),
("Perseverance", "Persévérance", "May perseverance support you one step at a time.", "Que la persévérance vous accompagne un pas après l’autre."),
("Aspiration", "Aspiration", "May your aspirations leave room for discovery and growth.", "Que vos aspirations laissent place à la découverte et au développement."),
("Momentum", "Élan", "May a renewed sense of momentum accompany your plans.", "Qu’un élan renouvelé accompagne vos projets."),
]

def words_for(theme):
    return NEW_YEAR_WORDS if theme == "new_year" else WORDS

def assignment(user, theme, period):
    from django.contrib.auth import get_user_model
    from django.db import transaction
    pool = words_for(theme)
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        existing = SeasonalAppreciation.objects.filter(user=user, theme=theme, period=period).first()
        if existing:
            return existing
        prior = list(SeasonalAppreciation.objects.filter(user=user, period=period).exclude(theme=theme))
        latest = SeasonalAppreciation.objects.filter(user=user).order_by("-id").first()
        if latest: prior.append(latest)
        excluded = set()
        for previous in prior:
            previous_pool = words_for(previous.theme)
            if 0 <= previous.word_index < len(previous_pool):
                excluded.update((previous_pool[previous.word_index][0].casefold(), previous_pool[previous.word_index][1].casefold()))
        options = [i for i, word in enumerate(pool) if word[0].casefold() not in excluded and word[1].casefold() not in excluded]
        return SeasonalAppreciation.objects.create(user=user, theme=theme, period=period, word_index=secrets.choice(options))
