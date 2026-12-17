# מאמן בלאקג'ק

אפליקציית תרגול מקומית. קלף נכנס רק כשהסימולטור מחלק אותו או כשמקלידים דרגה.

## הרצה

צריך Python 3 עם Tkinter.

```bash
cd blackjack-trainer
python3 -m blackjack_trainer
```

הנתונים נשמרים בקובץ `blackjack-trainer/data/trainer.sqlite`.

## בדיקות

```bash
cd blackjack-trainer
python3 -m unittest discover -s tests -v
```

## מה יש באפליקציה

- שולחן מדומה מול דילר
- הקלדה ידנית של דרגות
- מעקב אחרי קלפים שיצאו מהנעל
- ספירת Hi-Lo רצה
- המלצת אסטרטגיה בסיסית
- סטטיסטיקה לאורך זמן

אין העלאת תמונה, אין מצלמה, ואין קריאת משחק מצילום או מווידאו.
