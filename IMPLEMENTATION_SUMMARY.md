# תכונה חדשה: דוח סיכום ממצאים מרובה פרויקטים

## סיכום ההטמעה

הוספנו יכולת חדשה המאפשרת למשתמשים:
1. **בחירה של פרויקטים מרובים**
2. **יצירת שתי טבלאות מרכזיות**:
   - **טבלה 1 - ממצאים מפורטים**: כל גילוי בנפרד עם פרטים מלאים
   - **טבלה 2 - סיכום סטטיסטי**: אגרגציה וסטטיסטיקות לפי סוג חיה

---

## שינויים שבוצעו

### Backend (Python)

#### קובץ: `backend/app/api/detect.py`

**הוספנו:**
- import נוספים: `datetime`, `defaultdict`
- 3 Pydantic models חדשים:
  - `SummaryDetailRow` - שורה בטבלה המפורטת
  - `SummaryAggRow` - שורה בטבלה הסטטיסטית
  - `ProjectsSummary` - מחזיר של ה-API
- פונקציית עזר: `_get_species_hebrew(species: str)` - תרגום לעברית
- **API Endpoint חדש**: `GET /api/projects/summary?project_ids=1,2,3`
  - מקבל רשימה של project IDs
  - מחזיר שתי טבלאות: details + summary

**לוגיקה:**
1. אם אין project_ids, מחזיר טבלאות ריקות
2. אם יש project_id שלא קיים, זורק 404
3. מביא את כל ה-Detections עבור כל ה-Projects
4. בונה טבלת ממצאים מפורטת
5. מחשב סטטיסטיקות לכל סוג חיה (מין, מקסימום, ממוצע)
6. מאחד ממצאים לפי סוג חיה

---

### Frontend (React/TypeScript)

#### קובץ: `frontend/src/api.ts`

**הוספנו:**
- 3 טיפוסים TypeScript חדשים:
  - `SummaryDetailRow` - תואם לה-backend
  - `SummaryAggRow` - תואם לה-backend
  - `ProjectsSummary` - תואם לה-backend
- חיבור API חדש: `api.projectsSummary(projectIds: number[])`
  - מזימן: `GET /api/projects/summary?project_ids=1,2,3`

#### קובץ: `frontend/src/components/SummaryPanel.tsx` (חדש)

**קומפוננטה React חדשה עם:**
- **בחרן פרויקטים**:
  - Checkboxes לכל פרויקט
  - כפתורים: "בחר הכל", "בטל בחירה"
  - כפתור "צור דוח" (עם loading state)
  - הצגת שגיאות

- **שתי טבסים**:
  1. **ממצאים מפורטים** - טבלה עם עמודות:
     - סוג - עברית
     - סוג - אנגלית
     - בטחון (%)
     - שם קובץ
     - סוג קובץ (video/image)
     - זמן גילוי
     - פרויקט
     - משך זמן (00:15 - 00:23)

  2. **סיכום סטטיסטי** - טבלה עם עמודות:
     - סוג - עברית
     - סוג - אנגלית
     - מס' פרויקטים
     - סה"כ מופעים
     - בטחון ממוצע (%)
     - בטחון מינימום (%)
     - בטחון מקסימום (%)
     - מדיה (מס' קבצים)
     - טווח תאריכים
     - רשימת פרויקטים

- **יכולות ייצוא**: כפתור "ייצוא ל-CSV" לכל טבלה
  - פורמט: Unicode/עברית תמיד עובד

#### קובץ: `frontend/src/components/SummaryPanel.css` (חדש)

**סטיילינג:**
- תוכנית דו-עמודית (sidebar + content)
- טבלאות responsive עם scroll אופקי
- RTL (right-to-left) כברירת מחדל
- ניידות (mobile friendly)
- hover effects ו-focus states

#### קובץ: `frontend/src/App.tsx`

**שינויים:**
- import ל-`SummaryPanel`
- הוספנו טאב שלישי: `'summary'` ל-activeTab state
- הוספנו כפתור קנבוגציה: "דוח סיכום" (טאב #3)
- הוספנו rendering condition: `activeTab === 'summary' ? <SummaryPanel projects={projects} />`

---

## תוכן הטבלאות

### טבלה 1 - Detailed Findings (ממצאים מפורטים)

| עמודה | דוגמה | הערות |
|------|-------|-------|
| סוג - עברית | אריה | מתורגם דרך species_he.json |
| סוג - אנגלית | lion | מאיפה SpeciesNet |
| בטחון | 94.2 | ערך decimal * 100, מעוגל ל-1 |
| שם קובץ | safari_001.mp4 | שם המדיה המקורי |
| סוג קובץ | video | "video" או "image" |
| זמן גילוי | 2024-11-15 14:32 | מתאריך ה-MediaItem |
| פרויקט | Safari 2024 | שם הפרויקט |
| משך זמן | 00:15 - 00:23 | format: MM:SS - MM:SS (עבור video) |

### טבלה 2 - Summary Statistics (סיכום סטטיסטי)

| עמודה | דוגמה | הערות |
|------|-------|-------|
| סוג - עברית | אריה | מתורגם |
| סוג - אנגלית | lion | עברית + אנגלית בנפרד |
| מס' פרויקטים | 2 | COUNT(DISTINCT project_id) |
| סה"כ מופעים | 7 | COUNT(*) של כל ה-detections |
| בטחון ממוצע | 93.2 | AVG(confidence) * 100 |
| בטחון מינימום | 85 | MIN(confidence) * 100 |
| בטחון מקסימום | 97 | MAX(confidence) * 100 |
| מדיה | 5 | COUNT(DISTINCT media_id) |
| טווח תאריכים | 2024-11-15 - 2024-11-20 | MIN(created_at) - MAX(created_at) |
| רשימת פרויקטים | Safari 2024, Wildlife Study | כל הפרויקטים שהמין נמצא בהם |

---

## Flow של השימוש

1. משתמש עובר לטאב "דוח סיכום"
2. רואה רשימת כל הפרויקטים עם checkboxes
3. בוחר את הפרויקטים שרוצה
4. לוחץ "צור דוח"
5. טוען נתונים מה-API (GET /api/projects/summary?project_ids=1,2,3)
6. מציג שתי טבלאות:
   - טאב "ממצאים מפורטים" - כל גילוי בנפרד
   - טאב "סיכום סטטיסטי" - אגרגציה לפי מין
7. אפשרות לייצא כל טבלה ל-CSV

---

## בדיקות שבוצעו

✅ **TypeScript**: `tsc --noEmit` - אין שגיאות  
✅ **Python Syntax**: `py_compile` - כל הקבצים תקינים  
✅ **API Endpoint**: הופיע בקובץ detect.py בהצלחה  
✅ **React Component**: מופיע בApp.tsx בהצלחה  
✅ **CSS**: קובץ CSS נפרד עם RTL support  

---

## דוגמה לקריאה ל-API

```bash
GET /api/projects/summary?project_ids=1,2,3

Response:
{
  "details": [
    {
      "species_hebrew": "אריה",
      "species_english": "lion",
      "confidence": 94.2,
      "media_name": "safari_001.mp4",
      "media_type": "video",
      "detection_time": "2024-11-15 14:32",
      "project": "Safari 2024",
      "duration": "00:15 - 00:23"
    },
    ...
  ],
  "summary": [
    {
      "species_hebrew": "אריה",
      "species_english": "lion",
      "project_count": 2,
      "total_occurrences": 7,
      "avg_confidence": 93.2,
      "min_confidence": 85.0,
      "max_confidence": 97.0,
      "media_items": 5,
      "date_range": "2024-11-15 - 2024-11-20",
      "project_names": ["Safari 2024", "Wildlife Study"]
    },
    ...
  ]
}
```

---

## דרישות עתידיות (Optional)

1. **סינון מתקדם**: לפי confidence range, טווח תאריכים
2. **מיון מתאים**: לחיצה על כותרת העמודה לסדרון
3. **חיפוש**: search box לפי שם מין
4. **גרפים**: visualizations לסטטיסטיקות
5. **שמירה של דוח**: שמירה ל-PDF/Excel עם formatting

---

## קבצים שונו/נוצרו

```
backend/app/api/detect.py           [MODIFIED] - הוסף endpoint ו-models
frontend/src/api.ts                 [MODIFIED] - הוסף types וAPI call
frontend/src/App.tsx                [MODIFIED] - הוסף tab ו-component import
frontend/src/components/SummaryPanel.tsx      [CREATED] - קומפוננטה חדשה
frontend/src/components/SummaryPanel.css      [CREATED] - סטיילים
```

---

## הערות חשובות

- **עברית בעברית + אנגלית בנפרד**: דרך עמודות נפרדות כמו שביקשת
- **Species Mapping**: שימוש בקובץ `species_he.json` הקיים
- **RTL Support**: הטבלה וה-UI מוגדר ל-RTL (right-to-left)
- **CSV Export**: יצוא עם UTF-8 ו-Hebrew characters נכון
- **Performance**: שאילתה יעילה עם joins ו-aggregation ב-backend

