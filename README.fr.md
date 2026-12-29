# Lucarne-HA : Home Assistant dans la barre des tâches de Windows 11

[English](README.md) | **Français**

Lucarne-HA est un **client pour [Home Assistant](https://www.home-assistant.io/)**. Il permet de piloter ses lumières, scènes et autres appareils depuis la barre des tâches de Windows 11, dans un style inspiré de l’app Maison d’Apple.

**Il faut un serveur Home Assistant en fonctionnement.** L’application ne pilote aucun appareil par elle-même : toutes les commandes passent par votre Home Assistant.

*Projet indépendant, non affilié à Home Assistant.*

<p align="center"><img src="docs/screenshot.png" alt="Le panneau Lucarne-HA au-dessus de la barre des tâches" width="420"></p>

## Fonctions

- Tuiles pour les lumières, scènes, scripts, prises, ventilateurs et volets
- Clic pour allumer, éteindre ou lancer
- Glissement horizontal sur une lumière pour régler la luminosité
- Bouton « … » pour les couleurs
- Démarrage avec Windows (en option)
- Interface en anglais, en français sur un système français

## Installation

Il faut :

- un serveur Home Assistant accessible depuis le PC
- Windows 11 et Python 3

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
