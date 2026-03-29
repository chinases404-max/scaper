"""Скрипт для создания тестового CV файла"""
import os
from pathlib import Path

def create_test_cv():
    """Создает тестовый PDF файл для тестирования загрузки CV"""
    
    # Путь к файлу
    cv_path = Path(__file__).parent / "test_cv.pdf"
    
    try:
        # Пробуем создать PDF с помощью reportlab
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        
        c = canvas.Canvas(str(cv_path), pagesize=A4)
        
        # Заголовок
        c.setFont("Helvetica-Bold", 20)
        c.drawString(100, 800, "TEST CV - Jan Kowalski")
        
        # Контактная информация
        c.setFont("Helvetica", 12)
        c.drawString(100, 760, "=" * 50)
        c.drawString(100, 740, "Name: Jan Kowalski")
        c.drawString(100, 720, "Email: jan.kowalski@example.com")
        c.drawString(100, 700, "Phone: +48 123 456 789")
        c.drawString(100, 680, "Location: Warszawa, Poland")
        
        # Профессиональный опыт
        c.drawString(100, 640, "=" * 50)
        c.drawString(100, 620, "PROFESSIONAL EXPERIENCE:")
        c.drawString(100, 600, "• Hydraulik - Euro Group (2020 - Present)")
        c.drawString(100, 580, "  - Installation and repair of hydraulic systems")
        c.drawString(100, 560, "  - Maintenance of industrial equipment")
        c.drawString(100, 540, "  - Customer service and technical support")
        
        # Образование
        c.drawString(100, 500, "=" * 50)
        c.drawString(100, 480, "EDUCATION:")
        c.drawString(100, 460, "• Technical University, Mechanical Engineering (2015-2019)")
        
        # Навыки
        c.drawString(100, 420, "=" * 50)
        c.drawString(100, 400, "SKILLS:")
        c.drawString(100, 380, "• Hydraulic Systems")
        c.drawString(100, 360, "• Pneumatic Systems")
        c.drawString(100, 340, "• Technical Documentation")
        c.drawString(100, 320, "• Customer Service")
        
        # Языки
        c.drawString(100, 280, "=" * 50)
        c.drawString(100, 260, "LANGUAGES:")
        c.drawString(100, 240, "• Polish - Native")
        c.drawString(100, 220, "• English - Professional Working")
        
        c.save()
        print(f"✅ PDF создан: {cv_path}")
        return str(cv_path)
        
    except ImportError:
        # Если reportlab не установлен, создаем текстовый файл
        print("⚠️  reportlab не установлен, создаю текстовый файл...")
        
        txt_path = Path(__file__).parent / "test_cv.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("=" * 50 + "\n")
            f.write("TEST CV - Jan Kowalski\n")
            f.write("=" * 50 + "\n\n")
            f.write("Name: Jan Kowalski\n")
            f.write("Email: jan.kowalski@example.com\n")
            f.write("Phone: +48 123 456 789\n")
            f.write("Location: Warszawa, Poland\n\n")
            f.write("PROFESSIONAL EXPERIENCE:\n")
            f.write("- Hydraulik at Euro Group (2020 - Present)\n")
            f.write("  * Installation and repair of hydraulic systems\n")
            f.write("  * Maintenance of industrial equipment\n")
            f.write("  * Customer service and technical support\n\n")
            f.write("EDUCATION:\n")
            f.write("- Technical University, Mechanical Engineering (2015-2019)\n\n")
            f.write("SKILLS:\n")
            f.write("- Hydraulic Systems\n")
            f.write("- Pneumatic Systems\n")
            f.write("- Technical Documentation\n")
            f.write("- Customer Service\n\n")
            f.write("LANGUAGES:\n")
            f.write("- Polish: Native\n")
            f.write("- English: Professional Working\n")
        
        print(f"✅ TXT файл создан: {txt_path}")
        return str(txt_path)
    
    except Exception as e:
        print(f"❌ Ошибка при создании файла: {e}")
        return None

if __name__ == "__main__":
    print("🚀 Создание тестового CV файла...")
    cv_path = create_test_cv()
    
    if cv_path:
        print(f"\n✅ CV файл готов: {cv_path}")
        print(f"📄 Размер файла: {os.path.getsize(cv_path)} байт")
        print("\n📝 Используйте этот путь в запросе:")
        print(f'    "cv_path": "{cv_path}"')
    else:
        print("❌ Не удалось создать CV файл")