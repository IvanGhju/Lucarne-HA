# Lucarne-HA

[English](README.md) | **Français**

Une petite fenêtre sur la maison : une application pour Home Assistant dans la barre des tâches de Windows 11, inspirée de l’app Maison d’Apple.

<p align="center"><img src="docs/screenshot.png" alt="Le panneau Lucarne-HA au-dessus de la barre des tâches" width="420"></p>

## Fonctions

- Tuiles pour les lumières, scènes, scripts, prises, ventilateurs et volets
- Clic pour allumer, éteindre ou lancer
- Glissement horizontal sur une lumière pour régler la luminosité
- Bouton « … » pour les couleurs
- Démarrage avec Windows (en option)
- Interface en anglais, en français sur un système français

## Installation

Il faut Windows 11 et Python 3.

```powershell
py -m pip install -r requirements.txt
```

Puis double-cliquer sur `lucarne-ha.pyw`. L’icône apparaît près de l’horloge (ou derrière la flèche `^`).

## Configuration

1. Dans Home Assistant, ouvrir son profil, puis l’onglet Sécurité, et créer un jeton d’accès longue durée.
2. Dans l’application, saisir l’adresse et le jeton, charger les appareils et cocher les raccourcis.

## Données et sécurité

L’adresse et les raccourcis sont enregistrés dans `%APPDATA%\Lucarne-HA\config.json`. Le jeton est conservé dans le Gestionnaire d’identification Windows, jamais dans le projet. Avec une adresse en `http://`, le jeton circule en clair sur le réseau.

## Créer un exécutable (facultatif)

```powershell
py -m pip install pyinstaller
py -m PyInstaller --onefile --noconsole lucarne-ha.pyw
```

## Licence

[MIT](LICENSE) : libre d’utilisation, de modification et de partage, à condition de conserver la mention de copyright et la licence.
