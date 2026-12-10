import logging
import re
import requests
from typing import List, Dict, Any, Optional
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import yt_dlp
from backend.services.time_service import TimeService, NICHE_PROFILES

logger = logging.getLogger(__name__)

GEO_TO_LANG_MAP = {
    "KR": "ko",
    "JP": "ja",
    "VN": "vi",
    "US": "en", "GB": "en", "CA": "en", "AU": "en",
    "FR": "fr",
    "DE": "de",
    "ES": "es", "MX": "es", "AR": "es", "CO": "es", "CL": "es", "PE": "es",
    "BR": "pt", "PT": "pt",
    "RU": "ru",
    "TH": "th",
    "CN": "zh", "TW": "zh", "HK": "zh",
    "IT": "it",
    "IN": "hi",
    "ID": "id",
    # Tiếng Ả Rập — Trung Đông & Bắc Phi
    "SA": "ar", "AE": "ar", "EG": "ar", "IQ": "ar", "MA": "ar",
    "DZ": "ar", "TN": "ar", "LB": "ar", "JO": "ar", "KW": "ar",
    "QA": "ar", "BH": "ar", "OM": "ar", "YE": "ar", "LY": "ar", "SD": "ar",
}

NICHE_SEARCH_TEMPLATES = {
    "infidelity_revenge": {
        "ko": ['불륜 사이다 복수 사연 라디오', '사연 라디오 몰아보기', '사이다사연 참교육 라디오', '바람 피운 남편 참교육 사연'],
        "ja": ['修羅場 スカッとする話 朗読', '浮気 復讐 スカッと 朗読', '修羅場 不倫 ざまぁ 朗読'],
        "es": ['relatos de infidelidad y venganza', 'historias de traicion drama familiar podcast', 'relatos de infidelidad completos'],
        "vi": ['tâm sự ngoại tình trả thù radio', 'bắt gian ngoại tình trả thù podcast', 'truyện tâm sự đánh ghen có thật', 'tâm sự đêm khuya ngoại tình'],
        "en": ['cheating revenge drama stories podcast', 'infidelity betrayal stories full', 'caught cheating revenge stories narrated']
    },
    "father_inlaw_drama": {
        "ko": ['시댁 갈등 사이다사연 라디오', '시어머니 며느리 갈등 사연 라디오', '막장 시댁 참교육 사연 라디오', '사연 라디오 몰아보기'],
        "ja": ['義母 嫁 姑 確執 スカッと 朗読', '義実家 ざまぁ スカッとする話 朗読'],
        "es": ['drama suegra y nuera relatos completos', 'conflictos familiares historias podcast', 'historias de drama familiar audio'],
        "vi": ['tâm sự bố chồng nàng dâu radio', 'mẹ chồng nàng dâu tâm sự đêm khuya', 'xung đột gia đình câu chuyện có thật', 'truyện tâm sự gia đình cay đắng'],
        "en": ['mother in law drama stories podcast', 'toxic in laws stories narrated', 'family drama confessions full']
    },
    "mother_inlaw_drama": {
        "ko": ['시어머니 며느리 갈등 사연 라디오', '장모 사위 갈등 사연 라디오', '시댁 갈등 사이다사연 라디오', '사연 라디오 몰아보기'],
        "ja": ['姑 嫁いびり スカッと 朗読', '義母 撃退 ざまぁ スカッとする話 朗読'],
        "es": ['drama suegra y nuera relatos', 'historias de suegras drama familiar', 'conflictos familiares relatos podcast'],
        "vi": ['mẹ chồng nàng dâu drama radio', 'mẹ vợ con rể tâm sự gia đình', 'xung đột mẹ chồng nàng dâu có thật', 'tâm sự đêm muộn gia đình'],
        "en": ['mother in law drama stories podcast', 'toxic mother in law reddit stories', 'in laws drama stories narrated']
    },
    "reddit_stories": {
        "ko": ['사연 라디오 몰아보기', '네이트판 레전드 썰 라디오', '커뮤니티 레전드 썰 라디오', '오디오 드라마 사연'],
        "ja": ['2ch スカッと 伝説 朗読', '2ちゃんねる スレ 朗読 まとめ'],
        "es": ['reddit historias espanol podcast', 'historias de reddit venganza audio', 'relatos reddit espanol completos'],
        "vi": ['truyện reddit vietsub radio', 'tâm sự reddit kể chuyện audio', 'drama reddit có thật podcast'],
        "en": ['reddit stories podcast full', 'aita revenge drama narrated', 'best reddit confessions audio']
    },
    "line_chat_stories": {
        "ko": ['카톡 썰 사이다 모음', '카톡 사연 톡썰 드라마', '문자 썰 참교육 모음', '썰극장 카톡 대화'],
        "ja": ['LINE スカッと 話', 'LINE 修羅場 復讐', 'ライン ドラマ スカッとする話', 'LINE 浮気 ざまぁ'],
        "es": ['historias de chat whatsapp drama', 'conversaciones de texto infidelidad', 'chat stories espanol drama'],
        "vi": ['truyện tin nhắn trò chuyện drama', 'tin nhắn line bóc phốt ngoại tình', 'đọc tin nhắn hội thoại drama', 'chat story việt nam'],
        "en": ['texting story drama full', 'text message stories cheating', 'imessage chat drama stories', 'line chat story narrated']
    },
    "hoa_stories": {
        "ko": ['진상 이웃 참교육 썰', '아파트 갑질 사이다 사연', '미국 HOA 참교육 썰'],
        "ja": ['ご近所トラブル スカッと 朗読', '町内会 復讐 スカッとする話', '隣人 トラブル ざまぁ'],
        "es": ['historias de venganza vecinos HOA', 'vecinos molestos venganza reddit', 'historias de reddit vecinos'],
        "vi": ['hoa stories vietsub', 'trả thù hàng xóm khó tính reddit', 'truyện reddit trả thù ban quản lý'],
        "en": ['hoa revenge stories', 'hoa nightmare stories reddit', 'fuckhoa revenge stories podcast', 'entitled hoa president revenge']
    },
    "hfy_stories": {
        "ko": ['인류 최강 우주 SF 썰', 'HFY SF 오디오북', '외계인 인류 최강 이야기'],
        "ja": ['HFY SF 朗読', '人類最強 宇宙 SF ストーリー', 'SF オーディオドラマ 宇宙'],
        "es": ['historias HFY espanol', 'ciencia ficcion HFY relatos', 'humanos en el espacio historias'],
        "vi": ['truyện HFY vietsub', 'khoa học viễn tưởng loài người ngoài hành tinh', 'HFY stories tiếng việt'],
        "en": ['hfy stories', 'hfy sci fi stories narrated', 'humans are space orcs hfy', 'reddit hfy audiobook']
    },
    "drama_expose": {
        "ko": ['사건사고 이슈 폭로', '연예 이슈 정리', '논란 이슈 총정리'],
        "ja": ['炎上 事件 暴露 まとめ', '芸能界 闇 暴露'],
        "es": ['polemicas y drama youtube', 'historias de drama y secretos', 'exponiendo la verdad'],
        "vi": ['bóc phốt drama mới nhất', 'drama vạch trần sự thật', 'tin tức drama showbiz'],
        "en": ['drama expose commentary', 'youtube drama explained', 'truth exposed documentary']
    },
    "true_crime": {
        "ko": ['그것이 알고싶다 미제사건', '실화 범죄 미스터리', '한국 미제사건 실화'],
        "ja": ['未解決事件 迷宮入り', '実際の事件 凶悪事件 ドキュメンタリー'],
        "es": ['casos de misterio de la vida real', 'crimen real documental', 'casos criminales sin resolver'],
        "vi": ['hồ sơ vụ án có thật', 'kỳ án trinh thám phá án', 'tội phạm có thật bí ẩn'],
        "en": ['true crime documentary stories', 'real crime cases solved', 'mystery criminal investigation']
    },
    "horror_stories": {
        "ko": ['무서운 이야기 실화', '괴담 라디오', '공포 실화 썰'],
        "ja": ['本当にあった怖い話 朗読', '怪談 恐怖 実話'],
        "es": ['relatos de terror reales', 'historias de miedo reales', 'cuentos de terror paranormal'],
        "vi": ['truyện ma có thật đêm khuya', 'truyện ma kinh dị tâm linh', 'tâm linh kỳ bí'],
        "en": ['real horror stories true', 'scary stories narrated', 'creepy paranormal true stories']
    },
    "travel_vlog": {
        "ko": ['여행 브이로그', '세계여행 브이로그', '먹방 여행 브이로그'],
        "ja": ['旅行 vlog ひとり旅', '海外旅行 ドキュメンタリー'],
        "es": ['vlog de viajes y comida', 'viajes por el mundo vlog', 'explorando lugares comida'],
        "vi": ['vlog du lịch trải nghiệm', 'ẩm thực du lịch bốn phương', 'khám phá daily vlog'],
        "en": ['travel vlog documentary', 'street food and travel', 'travel lifestyle vlog']
    },
    "gaming": {
        "ko": ['게임 하이라이트', '게임 실황 플레이', '종합게임 플레이'],
        "ja": ['ゲーム実況 プレイ', 'ゲーム ハイライト 名場面'],
        "es": ['gameplay espanol', 'mejores momentos gaming', 'gameplay en espanol'],
        "vi": ['gameplay highlight tiếng việt', 'trải nghiệm game kịch tính', 'stream game hài hước'],
        "en": ['gaming highlights gameplay', 'game walkthrough review', 'best gaming moments']
    },
    "tech_ai": {
        "ko": ['it 테크 리뷰', 'ai 인공지능 활용법', '전자기기 언박싱'],
        "ja": ['ガジェット レビュー 最新', 'ai 活用法 ツール 最新情報'],
        "es": ['tecnologia inteligencia artificial', 'review tecnologia gadgets', 'tutoriales de inteligencia artificial'],
        "vi": ['đánh giá công nghệ trí tuệ nhân tạo', 'review đồ công nghệ mới', 'hướng dẫn công cụ ai'],
        "en": ['tech review artificial intelligence', 'latest tech gadgets review', 'ai tools tutorial']
    },
    "recap_stories": {
        "ko": ['영화 결말포함', '영화 리뷰 요약', '드라마 몰아보기 요약'],
        "ja": ['映画 解説 結末まで', '映画 あらすじ 要約'],
        "es": ['resumen de peliculas y series', 'resumen de pelicula drama', 'explicacion de peliculas'],
        "vi": ['review phim tóm tắt hay', 'tóm tắt phim điện ảnh', 'spoil phim nhanh'],
        "en": ['movie recap full story', 'film recap explained', 'movie summary storytelling']
    },
    "learn_english": {
        "ko": ['영어회화 꿀팁', '원어민 영어 표현', '기초 영어 패턴'],
        "ja": ['英会話 リスニング 練習', 'ネイティブ 英語 フレーズ'],
        "es": ['aprender ingles facil y rapido', 'curso de ingles conversacion', 'vocabulario en ingles'],
        "vi": ['học tiếng anh giao tiếp cơ bản', 'luyện nghe tiếng anh mỗi ngày', 'kỹ năng học tiếng anh'],
        "en": ['learn english conversation', 'daily english speaking practice', 'english listening practice']
    },
    "history_geopolitics": {
        "ko": ['세계사 역사 다큐', '전쟁사 다큐멘터리', '국제정세 지정학'],
        "ja": ['世界史 ドキュメンタリー', '戦争の歴史 地政学'],
        "es": ['historia mundial documental', 'geopolitica y guerras', 'documentales de historia'],
        "vi": ['lịch sử thế giới phóng sự', 'địa chính trị quốc tế', 'tư liệu chiến tranh lịch sử'],
        "en": ['world history documentary', 'geopolitics explained', 'historical warfare documentary']
    },
    "finance_money": {
        "ko": ['재테크 재정 경제', '주식 부동산 투자', '부자되는 습관'],
        "ja": ['資産運用 投資 初心者', 'お金の増やし方 副業'],
        "es": ['finanzas personales e inversiones', 'como ganar dinero negocios', 'educacion financiera'],
        "vi": ['tài chính cá nhân đầu tư', 'kinh doanh kiếm tiền thông minh', 'đầu tư chứng khoán bất động sản'],
        "en": ['personal finance investing', 'how to make money business', 'wealth building passive income']
    },
    "philosophy": {
        "ko": ['인생 명언 교훈', '인생 철학 동기부여', '마음공부 지혜'],
        "ja": ['人生の教訓 名言 哲学', '心を整える 智慧'],
        "es": ['lecciones de vida reflexion estoicismo', 'filosofia y motivacion', 'reflexiones para la vida'],
        "vi": ['bài học cuộc sống danh ngôn', 'triết lý sống chữa lành', 'động lực sống phát triển bản thân'],
        "en": ['stoicism life lessons philosophy', 'life wisdom motivation', 'philosophical life advice']
    },
    "christianity_bible": {
        "ko": ['말씀 기도 묵상', '성경 오디오 말씀', '기독교 설교 은혜'],
        "ja": ['聖書の言葉 祈り 礼拝', 'キリスト教 説教 賛美歌'],
        "es": ['estudio biblico reflexion oracion', 'predicas cristianas vida', 'palabra de dios diaria'],
        "vi": ['kinh thánh lời chúa mỗi ngày', 'bài giảng cơ đốc giáo đức tin', 'cầu nguyện tĩnh tâm lời chúa'],
        "en": ['bible study audio prayer', 'christian daily devotional', 'scripture reading sermon']
    },
    "buddhism": {
        "ko": ['불교 명상 법문', '마음 다스리는 법문', '부처님 말씀 힐링'],
        "ja": ['仏教 法話 瞑想 心の平安', 'ブッダの教え 説法'],
        "es": ['budismo ensenanzas meditacion', 'paz interior reflexion budista', 'filosofia budista meditacion'],
        "vi": ['lời phật dạy chữa lành tĩnh tâm', 'thuyết pháp phật giáo an lạc', 'thiền định lời phật dạy'],
        "en": ['buddhist wisdom teachings', 'healing peaceful meditation', 'inner peace buddhism philosophy']
    },
    "elderly_wisdom": {
        "ko": ['노후 인생 명언', '노년 인생 교훈', '은퇴 후 삶의 지혜'],
        "ja": ['老後の生き方 人生の知恵', 'シニア 人生の教訓'],
        "es": ['sabiduria de vida para la vejez', 'consejos para adultos mayores', 'lecciones para envejecer con paz'],
        "vi": ['tâm sự tuổi già bài học cuộc đời', 'lời khuyên tuổi trung niên già', 'dưỡng già an yên cuộc sống'],
        "en": ['aging wisdom life lessons', 'advice for growing older', 'elderly life reflections']
    },
    "astrology_horoscope": {
        "ko": ['오늘의 운세 띠별운세', '타로 카드 리딩', '신년 사주 운세'],
        "ja": ['占い タロット リーディング', '星座占い 運勢'],
        "es": ['horoscopo y tarot predicciones', 'astrologia signos del zodiaco', 'tarot interactivo'],
        "vi": ['tử vi 12 con giáp vận mệnh', 'xem bói phong thủy vận hạn', 'tarot thông điệp tương lai'],
        "en": ['daily horoscope tarot reading', 'astrology zodiac predictions', 'zodiac signs fortune']
    },
    "entertainment": {
        "ko": ['예능 레전드 모음', '웃긴 영상 챌린지', '재미있는 영상 모음'],
        "ja": ['おもしろ動画 爆笑', 'バラエティ 名場面'],
        "es": ['retos y entretenimiento viral', 'videos divertidos virales', 'desafios y comedia viral'],
        "vi": ['thử thách sinh tồn hài hước', 'giải trí triệu view viral', 'video hài hước giải trí'],
        "en": ['viral entertainment challenge', 'funny stunts challenge', 'trending entertainment comedy'],
        "ar": ['تحديات وترفيه فيرال', 'فيديوهات مضحكة عربية', 'تحديات ترفيهية']
    }
}

# =====================================================================
# Niche Search Templates bổ sung cho tiếng Ả Rập (AR)
# Áp dụng cho các quốc gia: SA (Ả Rập Xê Út), AE (UAE), EG (Ai Cập)...
# =====================================================================
for _niche, _ar_queries in {
    "infidelity_revenge": ["قصص خيانة زوجية حقيقية", "انتقام من الخيانة الزوجية", "خيانة وطلاق قصص واقعية"],
    "father_inlaw_drama": ["مشاكل الحماة والكنة قصص", "قصص عائلية صعبة حماة عروس", "دراما أسرية الحماة والزوج"],
    "mother_inlaw_drama": ["قصص حماة وكنة صعبة", "مشاكل زوجية مع العائلة قصص واقعية", "دراما عائلية حماة وزوجة ابنها"],
    "reddit_stories": ["قصص واقعية من حياتي", "حكايات حقيقية مؤلمة", "تجارب شخصية مؤثرة"],
    "line_chat_stories": ["قصص محادثات واتساب حقيقية", "محادثات نصية دراما وخيانة", "قصص شات ورسائل واقعية"],
    "hoa_stories": ["قصص انتقام من الجيران حقيقية", "قصص الجيران المزعجين والانتقام", "قصص جمعية الملاك والانتقام"],
    "hfy_stories": ["قصص خيال علمي الفضاء والبشر", "قصص HFY مترجمة خيال علمي", "حرب البشر والفضائيين قصة"],
    "horror_stories": ["قصص رعب حقيقية", "قصص مرعبة واقعية ليلية", "قصص جن وأرواح حقيقية"],
    "true_crime": ["جرائم حقيقية وثائقي", "قضايا جنائية حقيقية مثيرة", "أسرار وجرائم غامضة"],
    "philosophy": ["حكمة وعبر من الحياة", "دروس الحياة والحكمة العربية", "تأملات وفلسفة الحياة"],
    "christianity_bible": ["قراءة الإنجيل والكتاب المقدس", "تعاليم مسيحية وصلاة", "كلمة الرب والترنيم"],
    "finance_money": ["كيف تربح المال من الانترنت 2026", "أفكار مشاريع ناجحة صغيرة", "استثمار وادخار للمبتدئين"],
    "tech_ai": ["تقنية الذكاء الاصطناعي 2026", "أدوات الذكاء الاصطناعي مجاناً", "تطبيقات تقنية مفيدة"],
    "travel_vlog": ["جولة سياحية في السعودية", "أجمل الأماكن السياحية العربية", "رحلات وسفر في الوطن العربي"],
    "entertainment": ["تحديات وترفيه عربي فيرال", "فيديوهات مضحكة عربية", "مقاطع ترفيهية عربية"],
    "drama_expose": ["فضائح مشاهير العرب", "كشف أسرار حقيقية مشاهير", "فضائح وأسرار الحياة الخاصة"],
    "recap_stories": ["ملخص مسلسل عربي", "تلخيص أحداث مسلسل", "أحداث مسلسلات رمضانية"],
    "history_geopolitics": ["تاريخ الوطن العربي وثائقي", "تاريخ إسلامي ووثائقي", "أحداث تاريخية عربية مهمة"],
    "astrology_horoscope": ["أبراج اليوم 2026", "توقعات الأبراج الأسبوعية", "فنجان وطالع وقراءة الكف"],
    "elderly_wisdom": ["حكم ونصائح كبار السن", "وصايا وعبر الحياة", "خبرات وحكم من الكبار"],
    "buddhism": ["تأمل وسكينة روحية", "علاج نفسي روحاني هادئ", "راحة البال والتأمل الروحي"],
}.items():
    if _niche in NICHE_SEARCH_TEMPLATES:
        NICHE_SEARCH_TEMPLATES[_niche]["ar"] = _ar_queries

def detect_channel_language(text: str, target_geo: Optional[str] = None, channel_country: Optional[str] = None) -> str:
    """Xác định ngôn ngữ chính xác dựa trên ký tự đặc trưng, từ vựng cốt lõi và quốc gia kênh/thị trường.
    
    Thứ tự ưu tiên:
    1. Nhận dạng bằng ký tự đặc trưng CJK / Thái / Cyrillic / Việt (độ chính xác cao nhất)
    2. Chấm điểm từ vựng có trọng số (vô hiệu hoá các từ Đức/Pháp quá ngắn dễ nhầm)
    3. Fallback theo quốc gia kênh / thị trường mục tiêu
    """
    t = text.lower()
    
    # 1. Tiếng Hàn Quốc (Hangul: [가-힣ᄀ-ᇿ])
    if len(re.findall(r'[가-힣ᄀ-ᇿ]', text)) >= 2:
        return 'ko'
        
    # 2. Tiếng Nhật (Kana: [ぁ-んァ-ヶ])
    if len(re.findall(r'[ぁ-んァ-ヶ]', text)) >= 2:
        return 'ja'
        
    # 3. Tiếng Trung (Hanzi [\u4e00-\u9fff])
    if len(re.findall(r'[\u4e00-\u9fff]', text)) >= 3:
        return 'zh'

    # 4. Tiếng Thái
    if len(re.findall(r'[\u0e00-\u0e7f]', text)) >= 3:
        return 'th'

    # 5. Tiếng Ả Rập / Arabic ([\u0600-\u06ff] bao gồm toàn bộ bảng chữ cái Ả Rập)
    if len(re.findall(r'[\u0600-\u06ff]', text)) >= 2:
        return 'ar'

    # 6. Tiếng Nga / Cyrillic
    if len(re.findall(r'[а-яА-ЯёЁ]', text)) >= 3:
        return 'ru'

    # 6. Ký tự dấu thuần Việt (độ chính xác cao, dấu không xuất hiện trong ngôn ngữ Latin khác)
    vn_chars = r'[đăâêôơưảãạẳẵặẩẫậẻẽẹểễệỉĩịỏõọổỗộởỡợủũụửữựỳỷỹỵằầềồờừắấếốớứ]'
    vn_words = r'\b(và|của|trong|cho|với|không|người|chuyện|tâm sự|ngoại tình|trả thù|bắt gian|đánh ghen|gia đình|hài hước|ẩm thực|du lịch|cuộc sống|phim|tóm tắt|vụ án)\b'
    vn_score = len(re.findall(vn_chars, t)) * 2 + len(re.findall(vn_words, t)) * 5
    # Nếu đủ ký tự Việt đặc trưng, trả về ngay để tránh nhầm vs Tây Ban Nha
    if vn_score >= 6:
        return 'vi'

    # 7. Tiếng Tây Ban Nha đặc trưng (ưu tiên dấu ñ ¿ ¡ và từ dài độc đáo)
    es_chars = r'[ñ¿¡]'
    # Chỉ dùng các từ dài >= 4 ký tự hoặc từ độc quyền để tránh nhầm vs de/fr/en
    es_words = r'\b(historias|relatos|esposa|marido|familia|vida|traicion|traición|venganza|desamor|cuentos|infiel|infidelidad|pelicula|resumen|suegra|nuera|engaño|mujer|hombre|espanol|español)\b'
    es_score = len(re.findall(es_chars, t)) * 4 + len(re.findall(es_words, t)) * 4

    # 8. Tiếng Pháp đặc trưng (ưu tiên ký tự œ æ ç và từ độc quyền)
    fr_chars = r'[çœæ]'
    # Chỉ dùng từ dài >= 4 ký tự hoặc từ độc quyền
    fr_words = r'\b(dans|pour|avec|cette|film|histoire|femme|homme|mariage|trahison|vengeance|famille|amour|bonjour|française|français)\b'
    fr_score = len(re.findall(fr_chars, t)) * 4 + len(re.findall(fr_words, t)) * 4

    # 9. Tiếng Bồ Đào Nha đặc trưng (ưu tiên từ dài độc quyền)
    pt_words = r'\b(você|voce|não|nao|história|historia|traição|traicao|vingança|vinganca|infidelidade|esposa|marido|casamento|família|familia|português)\b'
    pt_score = len(re.findall(pt_words, t)) * 4

    # 10. Tiếng Đức đặc trưng
    # LƯU Ý: Các từ Đức ngắn như "und", "der", "die", "das", "ein", "mit" dễ xuất hiện
    # trong tên kênh tiếng Anh. Chỉ chấm điểm cao cho từ DÀI và ĐỘC QUYỀN của tiếng Đức.
    de_chars = r'[äöüÄÖÜß]'
    de_words = r'\b(nicht|geschichten|rache|affäre|betrogen|ehefrau|ehemann|familie|deutsch|deutschen|scheidung|untreue|rache)\b'
    de_score = len(re.findall(de_chars, t)) * 4 + len(re.findall(de_words, t)) * 4

    scores = {'vi': vn_score, 'es': es_score, 'fr': fr_score, 'pt': pt_score, 'de': de_score}
    best_lang, best_score = max(scores.items(), key=lambda x: x[1])
    # Yêu cầu ngưỡng điểm cao hơn (>= 4) để tránh false positive
    if best_score >= 4:
        return best_lang

    # 11. Dựa vào target_geo hoặc channel_country khi text ít ký tự đặc trưng
    eff_geo = (target_geo or channel_country or "").upper()
    if eff_geo in GEO_TO_LANG_MAP:
        return GEO_TO_LANG_MAP[eff_geo]

    return 'en'


QUERY_NICHE_RULES = [
    ('hfy_stories', [
        r'\bhfy\b', r'r/hfy', r'humanity\s+fuck\s+yeah', r'space\s+orcs', r'deathworlder', r'galactic\s+federation',
        r'hfy\s*stor', r'hfy\s*sci', r'truyện\s*hfy', r'인류\s*최강', r'人類最強\s*sf'
    ]),
    ('hoa_stories', [
        r'\bhoa\b', r'fuckhoa', r'homeowners\s+association', r'hoa\s*stor', r'hoa\s*revenge', r'hoa\s*karen', r'hoa\s*president',
        r'entitled\s+neighbor', r'neighbor\s+revenge', r'ban quản lý hoa', r'hàng xóm khó tính', r'진상\s*이웃', r'ご近所トラブル', r'町内会'
    ]),
    ('line_chat_stories', [
        r'\bline\b.*(スカッと|修羅場|復讐|浮気|物語|話|ざまぁ|chat|story|drama|trò chuyện|tin nhắn|對話)',
        r'ライン\s*(スカッと|修羅場|ドラマ|話|物語)',
        r'카톡\s*(썰|사이다|사연|대화|드라마|불륜|참교육)', r'카카오톡\s*썰', r'문자\s*썰', r'채팅\s*썰', r'썰극장', r'톡썰',
        r'tin nhắn', r'trò chuyện', r'chat\s*story', r'chat\s*stories', r'chat\s*drama', r'texting\s*stor', r'text\s*message\s*drama', r'imessage\s*drama',
        r'historias de chat', r'conversaciones de whatsapp', r'محادثات واتساب', r'قصص شات', r'line\s*trò chuyện', r'chủ đề line'
    ]),
    ('infidelity_revenge', [
        r'사이다\s*썰', r'사이다사연', r'바람', r'불륜', r'외도', r'참교육', r'상간', r'맞바람', r'톡썰', r'이혼', r'배신', r'복수',
        r'ngoại tình', r'bắt gian', r'đánh ghen', r'tiểu tam', r'trả thù', r'người thứ 3', r'con giáp thứ 13', r'phản bội', r'ly hôn',
        r'infidelidad', r'infiel', r'venganza', r'engaño', r'traición', r'traicion', r'amante',
        r'浮気', r'不倫', r'修羅場', r'スカッとする', r'ざまぁ',
        r'cheating', r'infidelity', r'revenge drama', r'betrayal', r'affair', r'caught cheating',
        r'خيانة', r'انتقام', r'طلاق'
    ]),
    ('father_inlaw_drama', [
        r'bố chồng', r'nàng dâu', r'bố chồng nàng dâu',
        r'시아버지', r'며느리', r'시댁\s*갈등', r'시누이', r'시동생',
        r'義父', r'嫁', r'suegro', r'nuera', r'father in law', r'daughter in law'
    ]),
    ('mother_inlaw_drama', [
        r'mẹ chồng', r'mẹ vợ', r'con rể', r'mẹ chồng nàng dâu', r'mẹ vợ con rể',
        r'시어머니', r'고부\s*갈등', r'고부갈등', r'시월드', r'장모', r'사위',
        r'義母', r'姑', r'婿', r'suegra', r'yerno', r'mother in law', r'son in law',
        r'حماة'
    ]),
    ('christianity_bible', [
        r'kinh thánh', r'lời chúa', r'cơ đốc', r'thánh ca', r'cầu nguyện', r'tin lành', r'công giáo', r'bài giảng',
        r'성경', r'말씀', r'기도', r'묵상', r'기독교', r'설교', r'하나님', r'예수', r'찬양', r'새벽기도',
        r'聖書', r'キリスト教', r'biblia', r'palabra de dios', r'predica', r'cristian', r'oración', r'oracion',
        r'bible', r'holy bible', r'scripture', r'gospel', r'jesus', r'devotional', r'sermon', r'christian',
        r'إنجيل', r'كتاب مقدس'
    ]),
    ('buddhism', [
        r'phật pháp', r'lời phật', r'chữa lành', r'thiền định', r'an lạc', r'đạo phật', r'kinh phật', r'thuyết pháp',
        r'불경', r'불교', r'법문', r'스님', r'부처님', r'명상', r'마음치유', r'반야심경',
        r'仏教', r'法話', r'ブッダ', r'説法', r'禅',
        r'budismo', r'meditacion', r'paz interior', r'buddhism', r'buddha teachings', r'dharma',
        r'تأمل روحي'
    ]),
    ('astrology_horoscope', [
        r'tử vi', r'12 con giáp', r'xem bói', r'bói bài', r'tarot', r'phong thủy', r'tướng số', r'vận mệnh',
        r'운세', r'사주', r'타로', r'별자리', r'신점', r'관상', r'손금', r'띠별운세',
        r'占い', r'タロット', r'星座占い', r'手相',
        r'horoscopo', r'horóscopo', r'astrologia', r'astrología', r'signos del zodiaco',
        r'horoscope', r'astrology', r'zodiac', r'tarot reading',
        r'أبراج', r'طالع'
    ]),
    ('reddit_stories', [
        r'reddit', r'truyện reddit', r'tâm sự reddit', r'aita', r'confessions',
        r'레딧', r'네이트판', r'커뮤니티\s*썰', r'2ch', r'2ちゃんねる', r'relatos reddit'
    ]),
    ('true_crime', [
        r'vụ án', r'kỳ án', r'trinh thám', r'phá án', r'giết người', r'hồ sơ vụ án',
        r'미제사건', r'그것이\s*알고싶다', r'실화\s*범죄',
        r'未解決事件', r'crimen real', r'asesino', r'true crime', r'murder case',
        r'جرائم حقيقية'
    ]),
    ('horror_stories', [
        r'truyện ma', r'kinh dị', r'tâm linh', r'rùng rợn',
        r'무서운\s*이야기', r'괴담', r'공포', r'귀신',
        r'怪談', r'relatos de terror', r'historias de miedo', r'horror stories', r'scary stories',
        r'قصص رعب'
    ]),
    ('recap_stories', [
        r'tóm tắt phim', r'review phim', r'spoil phim',
        r'결말포함', r'영화\s*리뷰', r'드라마\s*몰아보기',
        r'映画解説', r'ネタバレ', r'resumen de pelicula', r'movie recap',
        r'ملخص مسلسل'
    ]),
    ('travel_vlog', [
        r'du lịch', r'ẩm thực', r'review quán', r'vlog du lịch',
        r'여행\s*브이로그', r'먹방', r'旅行\s*vlog', r'vlog de viajes', r'travel vlog'
    ]),
    ('gaming', [
        r'gameplay', r'stream game', r'highlight game', r'liên quân', r'liên minh',
        r'게임', r'ゲーム実況', r'videojuegos', r'gaming', r'walkthrough'
    ]),
    ('tech_ai', [
        r'công nghệ', r'trí tuệ nhân tạo', r'ai tools', r'review điện thoại',
        r'테크', r'인공지능', r'ガジェット', r'tecnologia', r'tech review', r'artificial intelligence'
    ]),
    ('finance_money', [
        r'tài chính', r'đầu tư', r'chứng khoán', r'bất động sản', r'kiếm tiền',
        r'재테크', r'주식', r'부동산', r'資産運用', r'finanzas', r'investing', r'personal finance'
    ]),
    ('philosophy', [
        r'triết lý', r'khắc kỷ', r'danh ngôn', r'bài học cuộc sống',
        r'명언', r'인생철학', r'지혜', r'人生訓', r'estoicismo', r'stoicism', r'philosophy'
    ]),
    ('learn_english', [
        r'học tiếng anh', r'tiếng anh giao tiếp', r'luyện nghe tiếng anh',
        r'영어회화', r'원어민\s*영어', r'英会話', r'aprender ingles', r'learn english'
    ]),
    ('elderly_wisdom', [
        r'tuổi già', r'dưỡng già', r'tuổi xế chiều', r'노후', r'노년', r'황혼', r'老後', r'vejez', r'elderly wisdom'
    ]),
    ('spicy_18_drama', [
        r'chuyện đêm muộn', r'phòng the', r'thầm kín', r'18\+', r'19금', r'19금\s*사연'
    ]),
    ('drama_expose', [
        r'bóc phốt', r'showbiz', r'vạch trần', r'폭로', r'이슈\s*정리', r'炎上', r'polemicas', r'drama expose'
    ])
]

STORY_DRAMA_NICHES = {
    'infidelity_revenge', 'father_inlaw_drama', 'mother_inlaw_drama',
    'reddit_stories', 'line_chat_stories', 'hoa_stories', 'spicy_18_drama', 'drama_expose'
}

CONFLICTING_NICHES = {
    'infidelity_revenge': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'astrology_horoscope', 'learn_english', 'space_science'},
    'father_inlaw_drama': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'astrology_horoscope', 'learn_english', 'space_science'},
    'mother_inlaw_drama': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'astrology_horoscope', 'learn_english', 'space_science'},
    'reddit_stories': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'space_science'},
    'line_chat_stories': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'astrology_horoscope', 'learn_english', 'space_science'},
    'hoa_stories': {'buddhism', 'christianity_bible', 'gaming', 'tech_ai', 'history_geopolitics', 'astrology_horoscope', 'learn_english', 'space_science'},
    'hfy_stories': {'buddhism', 'christianity_bible', 'infidelity_revenge', 'father_inlaw_drama', 'mother_inlaw_drama', 'astrology_horoscope', 'learn_english', 'finance_money'},
    'christianity_bible': {'gaming', 'infidelity_revenge', 'spicy_18_drama', 'horror_stories', 'tech_ai', 'buddhism', 'astrology_horoscope'},
    'buddhism': {'gaming', 'infidelity_revenge', 'spicy_18_drama', 'horror_stories', 'tech_ai', 'christianity_bible', 'astrology_horoscope'},
    'astrology_horoscope': {'gaming', 'christianity_bible', 'tech_ai', 'learn_english'},
    'true_crime': {'gaming', 'christianity_bible', 'buddhism', 'tech_ai', 'learn_english'},
    'horror_stories': {'gaming', 'christianity_bible', 'buddhism', 'tech_ai', 'learn_english'},
    'tech_ai': {'buddhism', 'christianity_bible', 'infidelity_revenge', 'father_inlaw_drama', 'mother_inlaw_drama', 'astrology_horoscope'},
    'finance_money': {'gaming', 'horror_stories', 'spicy_18_drama', 'astrology_horoscope'},
    'learn_english': {'gaming', 'horror_stories', 'spicy_18_drama', 'astrology_horoscope', 'buddhism', 'christianity_bible'}
}


class CompetitorService:
    def __init__(self):
        self.ydl_opts = {
            'quiet': True,
            'skip_download': True,
            'no_warnings': True,
            'extract_flat': True,
            'socket_timeout': 15,
        }
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.time_service = TimeService()
        self._last_queries = []
        self._last_niche = ""

    def detect_query_niche(self, query: str) -> Optional[str]:
        """Tự động phân tích từ khóa tìm kiếm để xác định ngách nội dung cốt lõi của người dùng."""
        if not query:
            return None
        ql = query.lower().strip()
        for niche_key, patterns in QUERY_NICHE_RULES:
            for pat in patterns:
                if re.search(pat, ql):
                    return niche_key
        return None

    def _scrape_channel_avatar(self, channel_url: str) -> str:
        if not channel_url or 'results?search_query=' in channel_url:
            return ""
        try:
            r = requests.get(channel_url, headers=self.headers, timeout=5)
            matches = re.findall(r'(https://yt3\.(?:googleusercontent|ggpht)\.com/[a-zA-Z0-9_\-=]+)', r.text)
            valid = [m for m in matches if len(m) > 40 and not m.endswith('/ytc')]
            if valid:
                return valid[0]
            if matches:
                return matches[0]
        except Exception:
            pass
        return ""

    def is_short_or_shorts_channel(self, title: str = "", uploader: str = "", duration_sec: int = 0, url: str = "") -> bool:
        """Kiểm tra nghiêm ngặt xem video hoặc kênh có phải Shorts không."""
        t = (title or "").lower()
        ch = (uploader or "").lower()
        u = (url or "").lower()

        if "/shorts/" in u:
            return True
        ch_words = set(re.findall(r'\b\w+\b', ch))
        if "shorts" in ch or "쇼츠" in ch or "shorts" in ch_words:
            return True
        if any(tag in t for tag in ["#shorts", "#short", "#쇼츠", "#shortvideo", "#youtubeshorts"]):
            return True
        if 0 < duration_sec < 180:
            return True
        if duration_sec == 0:
            t_words = set(re.findall(r'\b\w+\b', t))
            if "shorts" in t_words or "쇼츠" in t:
                return True
        return False

    def is_music_or_topic_channel(self, title: str = "", uploader: str = "", description: str = "") -> bool:
        """Kiểm tra kênh hoặc video có phải MV / Nhạc / Topic channel không."""
        t = (title or "").lower()
        ch = (uploader or "").lower()
        
        if ch.endswith("- topic") or " - topic" in ch:
            return True
        if any(w in ch for w in ["vevo", "records", "discos", "official music"]):
            return True
        
        music_markers = [
            "official music video", "(official video)", "[official video]", 
            "(video oficial)", "[video oficial]", "videoclip oficial",
            "(audio oficial)", "[audio oficial]", "(audio)",
            "(letra)", "[letra]", "(lyrics)", "[lyrics]", "ft.", "feat."
        ]
        if any(m in t for m in music_markers):
            return True
        return False

    def is_tv_or_broadcast_network(self, title: str = "", uploader: str = "", description: str = "") -> bool:
        """Kiểm tra nghiêm ngặt xem kênh có phải là Đài truyền hình, Đài phát thanh, Hãng tin tức hoặc Tập đoàn truyền thông không.
        Mục tiêu: Đảm bảo tab đối thủ chỉ hiển thị các nhà sáng tạo nội dung độc lập (indie creators / drama story channels),
        loại bỏ hoàn toàn các đài quốc gia và kênh truyền hình chính thống như SBS, KBS, MBC, tvN, JTBC, VTV, BBC...
        """
        ch = (uploader or "").strip().lower()
        # Cũng kiểm tra title vì một số kênh có tên tiếng Anh nhưng title chứa tên đài
        t = (title or "").lower()
        desc = (description or "").lower()

        # 1. Các đài truyền hình & hệ thống kênh truyền hình Hàn Quốc
        # Lưu ý: dùng regex linh hoạt bắt cả "SBSnews", "sbs뉴스", "KBS2" v.v.
        kr_tv_patterns = [
            r'sbs\s*(plus|뉴스|news|스포츠|sports|funE|fun\s*e|드라마|drama|연예|joy|\d)',
            r'스플스',  # SBS Plus tiếng Hàn
            # Bắt SBS/KBS/MBC/tvN/JTBC dù kề ký tự Hàn hoặc Latin (lookbehind/lookahead Unicode-aware)
            r'(?:^|[\s\(\[_\-])sbs(?:$|[\s\)\]_\-뉴스드라마스포츠])',
            r'\bsbs\b',
            r'kbs\s*(\d|뉴스|news|drama|joy|world|스포츠|sports|n\b)',
            r'\bkbs\b',
            r'mbc\s*(\d|뉴스|news|drama|every1|스포츠|sports)',
            r'\bmbc\b',
            r'tvn\s*(드라마|drama|story|show|스타일|스타)',
            r'\btvn\b', r'tvn드라마', r'tvn스타',
            r'jtbc\s*(드라마|drama|voyage|스튜디오)',
            r'\bjtbc\b', r'jtbc스튜디오',
            r'\bmbn\b', r'\bytn\b', r'\bebs\b',
            r'채널\s*a', r'channel\s*a',
            r'tv\s*조선', r'tv\s*chosun',
            r'연합뉴스', r'엠비씨', r'케이비에스', r'에스비에스', r'제이티비씨', r'티비엔',
        ]
        for pat in kr_tv_patterns:
            if re.search(pat, ch) or re.search(pat, t):
                return True

        # 2. Các đài truyền hình, cơ quan báo chí & thông tấn Việt Nam
        vn_tv_patterns = [
            r'\bvtv\d*\b', r'\bhtv\d*\b', r'\bthvl\d*\b', r'\bvtc\d*\b', r'\bvov\b',
            r'truyền hình', r'báo thanh niên', r'báo tuổi trẻ', r'báo người lao động',
            r'vnexpress', r'báo dân trí', r'tiền phong', r'vtc now', r'vtv giải trí', r'thvl phim',
            r'truyenhinh'
        ]
        for pat in vn_tv_patterns:
            if re.search(pat, ch) or re.search(pat, t):
                return True

        # 3. Các đài truyền hình, hãng tin tức & tập đoàn giải trí toàn cầu (Mỹ, Anh...)
        global_tv_patterns = [
            r'\bbbc\b', r'\bcnn\b', r'\bmsnbc\b', r'\bcnbc\b',
            r'\babc\s*news\b', r'\bfox\s*news\b', r'\bcbs\s*news\b', r'\bnbc\s*news\b',
            r'\bap\s*news\b', r'\breuters\b', r'\bbloomberg\b',
            r'\bnew york times\b', r'\bwashington post\b', r'\bwall street journal\b',
            r'\bnetflix\b', r'\bhbo\b', r'\bwarner bros\b', r'\bparamount\b', r'\bdisney\+\b',
            r'\bdiscovery channel\b', r'\bnational geographic\b', r'\bespn\b'
        ]
        for pat in global_tv_patterns:
            if re.search(pat, ch) or re.search(pat, t):
                return True

        # 4. Các đài truyền hình Nhật Bản
        jp_tv_patterns = [
            r'\bnhk\b', r'\btbs\s*(tv|テレビ|\b)',
            r'フジテレビ', r'fuji\s*tv', r'テレビ朝日', r'tv\s*asahi',
            r'テレビ東京', r'tv\s*tokyo', r'日本テレビ', r'\bntv\b'
        ]
        for pat in jp_tv_patterns:
            if re.search(pat, ch) or re.search(pat, t):
                return True

        # 5. Phát hiện bổ sung qua description: kênh đài lớn thường khai báo "official channel of" hoặc "방송"
        if desc:
            if re.search(r'official (channel|page|account) of\s+(sbs|kbs|mbc|tvn|jtbc|mbn|ytn|nhk|bbc|cnn)', desc):
                return True
            if re.search(r'(방송국|공식\s*채널|공영\s*방송)', desc):
                return True

        return False

    def _build_search_queries(
        self,
        current_channel_name: str,
        top_keywords: List[Dict[str, Any]],
        channel_tags: Optional[List[str]] = None,
        channel_description: Optional[str] = None,
        video_titles: Optional[List[str]] = None,
        target_geo: Optional[str] = None,
        channel_country: Optional[str] = None,
        niche: Optional[str] = None,
        custom_query: Optional[str] = None
    ) -> List[str]:
        """Tạo danh sách các truy vấn ngách đắt giá nhất, đại diện cho toàn bộ thể loại kênh và chuẩn ngôn ngữ."""
        if custom_query and custom_query.strip():
            cq = custom_query.strip()
            queries = [cq]
            q_niche = niche or self.detect_query_niche(cq)
            q_lang = detect_channel_language(cq, target_geo=target_geo, channel_country=channel_country)
            if q_niche and q_niche in NICHE_SEARCH_TEMPLATES:
                n_templates = NICHE_SEARCH_TEMPLATES[q_niche]
                related = n_templates.get(q_lang, n_templates.get("en", []))
                for r in related:
                    if r.lower() != cq.lower() and r not in queries:
                        queries.append(r)
            return queries[:4]

        queries = []
        all_text = f"{current_channel_name} {' '.join(channel_tags or [])} {channel_description or ''} {' '.join(video_titles or [])}".lower()
        lang = detect_channel_language(all_text, target_geo=target_geo, channel_country=channel_country)

        # 1. Khai thác mẫu truy vấn chuyên biệt theo ngách và ngôn ngữ
        if niche and niche in NICHE_SEARCH_TEMPLATES:
            n_templates = NICHE_SEARCH_TEMPLATES[niche]
            queries.extend(n_templates.get(lang, n_templates.get("en", [])))

        # 2. Khai thác Channel Tags & Top Keywords chất lượng có cùng hệ ngôn ngữ
        def is_tag_matching_lang(tg: str) -> bool:
            if lang == 'ko':
                return bool(re.search(r'[가-힣]', tg))
            elif lang == 'ja':
                return bool(re.search(r'[ぁ-んァ-ヶ]', tg))
            elif lang == 'zh':
                return bool(re.search(r'[\u4e00-\u9fff]', tg))
            elif lang == 'vi':
                return bool(re.search(r'[àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]', tg.lower()))
            return True

        if channel_tags:
            for tag in channel_tags:
                clean_tag = str(tag).strip().strip('"').strip("'")
                words = clean_tag.split()
                if 1 <= len(words) <= 4 and is_tag_matching_lang(clean_tag) and clean_tag.lower() not in [q.lower() for q in queries]:
                    queries.append(clean_tag)

        for kw in (top_keywords or [])[:5]:
            val = kw.get('keyword') if isinstance(kw, dict) else str(kw)
            val = (val or '').strip()
            words = val.split()
            if 1 <= len(words) <= 4 and is_tag_matching_lang(val) and val.lower() not in [q.lower() for q in queries]:
                queries.append(val)

        if not queries:
            queries = [current_channel_name]

        return queries[:4]

    def find_similar_channels(
        self,
        current_channel_name: str,
        current_channel_url: str,
        top_keywords: List[Dict[str, Any]],
        channel_tags: Optional[List[str]] = None,
        channel_description: Optional[str] = None,
        video_titles: Optional[List[str]] = None,
        target_geo: Optional[str] = None,
        channel_country: Optional[str] = None,
        niche: Optional[str] = None,
        custom_query: Optional[str] = None,
        limit: int = 6,
        api_key: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Tìm kiếm các kênh đối thủ UY TÍN, ĐANG HOẠT ĐỘNG MẠNH trong cùng ngách:
        - Quét cả video viral hàng đầu và kênh trực tiếp để tìm đúng những creator đang dẫn đầu ngách.
        - Khớp đúng 100% ngôn ngữ và chủ đề của kênh đang phân tích theo quốc gia mục tiêu.
        - Lọc bỏ hoàn toàn kênh mới 0 sub, kênh rác, kênh Shorts và kênh MV/Nhạc.
        """
        queries = self._build_search_queries(
            current_channel_name=current_channel_name,
            top_keywords=top_keywords,
            channel_tags=channel_tags,
            channel_description=channel_description,
            video_titles=video_titles,
            target_geo=target_geo,
            channel_country=channel_country,
            niche=niche,
            custom_query=custom_query
        )
        self._last_queries = queries
        self._last_niche = niche or ""
        effective_target_niche = niche or (self.detect_query_niche(custom_query) if custom_query else None)
        logger.info(f"Finding established competitors for '{current_channel_name or custom_query}' [Geo: {target_geo}, Niche: {effective_target_niche}] with queries: {queries}")

        all_target_text = f"{custom_query or ''} {current_channel_name} {' '.join(channel_tags or [])} {channel_description or ''} {' '.join(video_titles or [])}".lower()
        target_lang = detect_channel_language(all_target_text, target_geo=target_geo, channel_country=channel_country)
        is_music_target = any(w in all_target_text for w in ['music', 'música', 'singer', 'ca sĩ', 'bài hát', 'nhạc'])

        candidates_map: Dict[str, Dict[str, Any]] = {}
        candidate_ids: set = set()  # Dùng set để O(1) lookup thay O(n)

        # Chuẩn bị tham số khu vực cho YouTube Search API
        region_param = f"&regionCode={target_geo.upper()}" if target_geo and target_geo.upper() not in ["GLOBAL", "ALL"] else ""
        lang_param = f"&relevanceLanguage={target_lang}" if target_lang else ""

        # =========================================================================
        # Chiến lược 1: Tìm kiếm đối thủ thực tế qua YouTube Data API v3
        # Quét video thịnh hành nhất trong ngách để lấy creator thực sự + quét kênh
        # =========================================================================
        if api_key and api_key.strip():
            try:
                for q in queries:
                    # 1.1 Quét video hàng đầu trong ngách để tìm kênh đứng sau các video viral đó
                    v_search_url = f"https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&q={requests.utils.quote(q)}{region_param}{lang_param}&order=relevance&maxResults=12&key={api_key.strip()}"
                    v_res = requests.get(v_search_url, timeout=7).json()
                    for it in v_res.get('items', []):
                        snip = it.get('snippet', {})
                        c_id = snip.get('channelId')
                        c_name = snip.get('channelTitle', '')
                        v_title = snip.get('title', '')

                        if not c_id or not c_name or c_id in candidate_ids:
                            continue

                        # Bỏ qua chính kênh hiện tại
                        if current_channel_name and (current_channel_name.lower() in c_name.lower() or c_name.lower() in current_channel_name.lower()):
                            continue
                        if current_channel_url and c_id in current_channel_url:
                            continue

                        if self.is_short_or_shorts_channel(title=v_title, uploader=c_name):
                            continue
                        if not is_music_target and self.is_music_or_topic_channel(title=v_title, uploader=c_name):
                            continue
                        if self.is_tv_or_broadcast_network(uploader=c_name, title=v_title):
                            continue

                        candidate_ids.add(c_id)
                        candidates_map[c_id] = {
                            'channel_name': c_name,
                            'title': c_name,
                            'name': c_name,
                            'channel_id': c_id,
                            'channel_url': f"https://www.youtube.com/channel/{c_id}",
                            'url': f"https://www.youtube.com/channel/{c_id}",
                            'avatar_url': '',
                            'avatar': '',
                            'thumbnail': '',
                            'description': '',
                            'subscriber_count': 0,
                            'video_count': 0,
                            'total_views': 0,
                            'avg_views': 0,
                            'avg_views_sample': 0,
                            'sample_matched_videos': 1,
                            'top_video_title': v_title,
                            'top_video_views': 0,
                            'is_verified': False
                        }

                    # 1.2 Quét trực tiếp type=channel để bổ sung kênh mang từ khóa ngách
                    c_search_url = f"https://www.googleapis.com/youtube/v3/search?part=snippet&type=channel&q={requests.utils.quote(q)}{region_param}{lang_param}&maxResults=4&key={api_key.strip()}"
                    c_res = requests.get(c_search_url, timeout=6).json()
                    for it in c_res.get('items', []):
                        snip = it.get('snippet', {})
                        c_id = snip.get('channelId')
                        c_name = snip.get('channelTitle', '')
                        c_desc = snip.get('description', '')

                        if not c_id or not c_name or c_id in candidate_ids:
                            continue

                        if current_channel_name and (current_channel_name.lower() in c_name.lower() or c_name.lower() in current_channel_name.lower()):
                            continue
                        if current_channel_url and c_id in current_channel_url:
                            continue

                        if self.is_short_or_shorts_channel(uploader=c_name):
                            continue
                        if not is_music_target and self.is_music_or_topic_channel(uploader=c_name, description=c_desc):
                            continue
                        if self.is_tv_or_broadcast_network(uploader=c_name, description=c_desc):
                            continue

                        thumb = (snip.get('thumbnails', {}).get('high') or snip.get('thumbnails', {}).get('medium') or snip.get('thumbnails', {}).get('default', {})).get('url', '')

                        candidate_ids.add(c_id)
                        candidates_map[c_id] = {
                            'channel_name': c_name,
                            'title': c_name,
                            'name': c_name,
                            'channel_id': c_id,
                            'channel_url': f"https://www.youtube.com/channel/{c_id}",
                            'url': f"https://www.youtube.com/channel/{c_id}",
                            'avatar_url': thumb,
                            'avatar': thumb,
                            'thumbnail': thumb,
                            'description': c_desc,
                            'subscriber_count': 0,
                            'video_count': 0,
                            'total_views': 0,
                            'avg_views': 0,
                            'avg_views_sample': 0,
                            'sample_matched_videos': 1,
                            'top_video_title': '',
                            'top_video_views': 0,
                            'is_verified': False
                        }

                # 1.3 Lấy thông số chi tiết (Subscribers, Views, Videos, Avatar) cho tất cả ứng viên
                if candidate_ids:
                    chunk = list(candidate_ids)[:45]
                    detail_url = f"https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&id={','.join(chunk)}&key={api_key.strip()}"
                    d_res = requests.get(detail_url, timeout=8).json()
                    
                    for d_it in d_res.get('items', []):
                        d_id = d_it.get('id')
                        st = d_it.get('statistics', {})
                        sn = d_it.get('snippet', {})
                        if d_id in candidates_map:
                            subs = int(st.get('subscriberCount') or 0)
                            v_cnt = int(st.get('videoCount') or 0)
                            tot_v = int(st.get('viewCount') or 0)
                            avg_v = int(tot_v / max(v_cnt, 1)) if tot_v > 0 else 0
                            
                            candidates_map[d_id]['subscriber_count'] = subs
                            candidates_map[d_id]['video_count'] = v_cnt
                            candidates_map[d_id]['total_views'] = tot_v
                            candidates_map[d_id]['avg_views'] = avg_v
                            candidates_map[d_id]['avg_views_sample'] = avg_v
                            candidates_map[d_id]['is_verified'] = subs >= 100000
                            candidates_map[d_id]['description'] = sn.get('description', '') or candidates_map[d_id]['description']
                            candidates_map[d_id]['country'] = sn.get('country', '')
                            
                            thumbs = sn.get('thumbnails', {})
                            if thumbs:
                                av = (thumbs.get('high') or thumbs.get('medium') or thumbs.get('default', {})).get('url', '')
                                if av:
                                    candidates_map[d_id]['avatar_url'] = av
                                    candidates_map[d_id]['avatar'] = av
                                    candidates_map[d_id]['thumbnail'] = av

            except Exception as api_err:
                logger.warning(f"Lỗi khi tìm kênh qua YouTube API: {api_err}")

        # Lọc nghiêm ngặt: KÊNH ĐỐI THỦ THỰC SỰ (Sub >= 1.000 hoặc Tổng view >= 20.000, ít nhất 3 video, không phải đài truyền hình)
        established_candidates = []
        for c in candidates_map.values():
            subs = c.get('subscriber_count', 0)
            vids = c.get('video_count', 0)
            tot_v = c.get('total_views', 0)
            c_name = c.get('channel_name', '')
            c_desc = c.get('description', '')

            if self.is_tv_or_broadcast_network(uploader=c_name, description=c_desc):
                continue

            if (subs >= 3000 or (subs >= 1500 and tot_v >= 80000)) and vids >= 3:
                established_candidates.append(c)

        # =========================================================================
        # 1.4 Phân tích video thực tế của các kênh ứng viên để xác định đúng chủ đề cốt lõi
        # =========================================================================
        if api_key and api_key.strip() and established_candidates:
            def _fetch_candidate_videos(cand: Dict[str, Any]):
                c_id = cand.get('channel_id')
                if not c_id:
                    return
                uploads_id = 'UU' + c_id[2:]
                try:
                    pl_url = f"https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&playlistId={uploads_id}&maxResults=5&key={api_key.strip()}"
                    p_res = requests.get(pl_url, timeout=5).json()
                    items = p_res.get('items', [])
                    v_titles = [it.get('snippet', {}).get('title', '') for it in items if it.get('snippet', {}).get('title')]
                    cand['sample_video_titles'] = v_titles
                    if v_titles and not cand.get('top_video_title'):
                        cand['top_video_title'] = v_titles[0]
                except Exception:
                    pass

            with ThreadPoolExecutor(max_workers=min(10, len(established_candidates))) as pool:
                list(pool.map(_fetch_candidate_videos, established_candidates))

        # Phân tích và gán nhãn chủ đề thực tế cho từng kênh ứng viên
        for cand in established_candidates:
            sample_titles = cand.get('sample_video_titles') or ([cand['top_video_title']] if cand.get('top_video_title') else [])
            # Kiểm tra xem kênh có phải chuyên Shorts không qua danh sách video thực tế
            shorts_cnt = sum(1 for t in sample_titles if any(s in t.lower() for s in ['#shorts', '#short', '#쇼츠', '#썰쇼츠']))
            if shorts_cnt >= 2:
                cand['is_shorts_channel'] = True

            v_objs = [{'title': t} for t in sample_titles]
            cand_niche = self.time_service.detect_channel_niche(
                videos=v_objs,
                channel_keywords=[],
                channel_title=cand.get('channel_name', ''),
                channel_description=cand.get('description', '')
            )
            cand['detected_niche'] = cand_niche
            cand['niche_name'] = NICHE_PROFILES.get(cand_niche, {}).get('name_vi') or 'Cùng Chủ Đề'

        # Chấm điểm độ tương đồng ngách & ngôn ngữ để đưa đúng đối thủ thực sự lên đầu
        def _score_candidate(cand: Dict[str, Any]) -> int:
            if cand.get('is_shorts_channel'):
                return -999  # Loại bỏ hoàn toàn kênh chuyên làm Shorts khi tìm đối thủ

            sample_titles = cand.get('sample_video_titles') or ([cand['top_video_title']] if cand.get('top_video_title') else [])
            text = (cand['channel_name'] + ' ' + cand.get('description', '') + ' ' + ' '.join(sample_titles)).lower()
            cand_country = cand.get('country', '')
            score = 0
            cand_lang = detect_channel_language(text, target_geo=cand_country, channel_country=cand_country)

            # Khớp ngôn ngữ của kênh phân tích / từ khóa tìm kiếm
            if target_lang == 'ko':
                if not re.search(r'[가-힣]', text):
                    return -999  # Loại bỏ hoàn toàn kênh ngoại lai khi đang phân tích kênh Hàn Quốc
                score += 80
            elif target_lang == 'ja':
                if not re.search(r'[ぁ-んァ-ヶ]', text):
                    return -999
                score += 80
            elif target_lang == 'zh':
                if not re.search(r'[\u4e00-\u9fff]', text):
                    return -999
                score += 80
            elif target_lang == 'ar':
                if not re.search(r'[\u0600-\u06ff]', text):
                    return -999  # Kênh Ả Rập chỉ nhận kênh có ký tự Ả Rập
                score += 80
            elif target_lang == 'vi':
                if re.search(r'[가-힣ぁ-んァ-ヶ\u0e00-\u0e7f]', text):
                    return -999
                score += 60 if cand_lang == 'vi' else -50
            else:
                if cand_lang == target_lang:
                    score += 60
                else:
                    score -= 40

            if target_geo and cand_country and cand_country.upper() == target_geo.upper():
                score += 30

            # Khớp chủ đề ngách dựa trên phân tích video thực tế của kênh
            if effective_target_niche:
                c_niche = cand.get('detected_niche')
                if c_niche == effective_target_niche:
                    score += 150  # Khớp chính xác 100% chủ đề ngách
                elif effective_target_niche in STORY_DRAMA_NICHES and c_niche in STORY_DRAMA_NICHES:
                    score += 90   # Cùng họ thể loại drama / truyện tâm sự
                elif c_niche in CONFLICTING_NICHES.get(effective_target_niche, set()):
                    return -999   # Loại bỏ hoàn toàn kênh lệch chủ đề (ví dụ: Phật giáo/tin tức/game khi tìm chuyện gia đình)
                else:
                    score -= 40

            # Thưởng điểm cho kênh cùng định dạng kể chuyện audio drama / podcast dài
            format_markers = ['라디오', '몰아보기', '신청사연', '오디오', '사연극장', 'tâm sự', 'radio', 'podcast', 'kể chuyện', 'relatos', 'narrated']
            format_matches = sum(1 for m in format_markers if m in text)
            if format_matches > 0:
                score += min(50, format_matches * 20)

            # Khớp từ khóa chủ đề ngách
            for q in queries:
                q_words = [w for w in q.lower().split() if len(w) > 1]
                overlap = sum(1 for w in q_words if w in text)
                score += overlap * 10

            # Ưu tiên kênh đối thủ cùng hạng cân (5.000 - 800.000 subs)
            subs = cand.get('subscriber_count', 0)
            if 5000 <= subs <= 500000:
                score += 35
            elif 500000 < subs <= 1500000:
                score += 25
            elif subs > 0:
                score += 10

            # Có video tiêu biểu viral
            if cand.get('top_video_title'):
                score += 20

            # Lượt xem trung bình
            avg_v = cand.get('avg_views', 0)
            score += min(20, avg_v // 5000)
            return score

        # Lọc bỏ các kênh điểm âm do sai ngôn ngữ hoặc sai chủ đề
        established_candidates = [c for c in established_candidates if _score_candidate(c) > 0]
        established_candidates.sort(key=_score_candidate, reverse=True)
        final_candidates = established_candidates[:limit]

        # =========================================================================
        # Chiến lược 2: Fallback yt-dlp nếu không có API Key hoặc chưa đủ kênh
        # =========================================================================
        if len(final_candidates) < limit:
            try:
                with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                    fallback_q = queries[0] if queries else current_channel_name
                    res = ydl.extract_info(f"ytsearch25:{fallback_q}", download=False)
                    if res and res.get('entries'):
                        existing_ids = {c.get('channel_id') for c in final_candidates if c.get('channel_id')}
                        existing_names = {c.get('channel_name', '').lower() for c in final_candidates}

                        for entry in res['entries']:
                            if not entry:
                                continue
                            uploader = entry.get('channel') or entry.get('uploader') or ''
                            uploader_id = entry.get('channel_id') or ''
                            uploader_url = entry.get('channel_url') or entry.get('uploader_url') or (f"https://www.youtube.com/channel/{uploader_id}" if uploader_id else '')
                            
                            if not uploader or uploader.lower() in existing_names or (uploader_id and uploader_id in existing_ids):
                                continue
                            if current_channel_name and (current_channel_name.lower() in uploader.lower() or uploader.lower() in current_channel_name.lower()):
                                continue

                            v_title = entry.get('title', '')
                            v_dur = entry.get('duration') or 0
                            v_views = entry.get('view_count') or 0
                            
                            if self.is_short_or_shorts_channel(title=v_title, uploader=uploader, duration_sec=v_dur):
                                continue
                            if not is_music_target and self.is_music_or_topic_channel(title=v_title, uploader=uploader):
                                continue
                            if self.is_tv_or_broadcast_network(uploader=uploader, title=v_title):
                                continue

                            # Kiểm tra ngôn ngữ tối thiểu cho fallback
                            cand_text = f"{uploader} {v_title}"
                            if target_lang == 'ko' and not re.search(r'[가-힣]', cand_text):
                                continue
                            if target_lang == 'ja' and not re.search(r'[ぁ-んァ-ヶ]', cand_text):
                                continue
                            if target_lang == 'zh' and not re.search(r'[\u4e00-\u9fff]', cand_text):
                                continue
                            if target_lang == 'ar' and not re.search(r'[\u0600-\u06ff]', cand_text):
                                continue
                            # Fallback tiếng Việt: loại bỏ kênh không có ký tự tiếng Việt hoặc tiếng Anh thuần
                            if target_lang == 'vi':
                                vn_char_found = bool(re.search(r'[đăâêôơưảãạẳẵặẩẫậẻẽẹểễệỉĩịỏõọổỗộởỡợủũụửữựỳỷỹỵằầềồờừắấếốớứ]', cand_text))
                                # Nếu không có ký tự Việt đặc trưng và cũng không có GEO target_geo==VN → bỏ
                                if not vn_char_found and (target_geo or '').upper() == 'VN':
                                    continue

                            # Chỉ nhận video có lượt view tốt (>= 2000 view)
                            if v_views < 2000:
                                continue

                            cand_niche = self.time_service.detect_channel_niche(
                                videos=[{'title': v_title}],
                                channel_keywords=[],
                                channel_title=uploader,
                                channel_description=''
                            )

                            final_candidates.append({
                                'channel_name': uploader,
                                'title': uploader,
                                'name': uploader,
                                'channel_id': uploader_id,
                                'channel_url': uploader_url,
                                'url': uploader_url,
                                'avatar_url': '',
                                'avatar': '',
                                'thumbnail': '',
                                'sample_matched_videos': 1,
                                'avg_views_sample': v_views,
                                'avg_views': v_views,
                                'subscriber_count': 0,
                                'is_verified': False,
                                'top_video_title': v_title,
                                'top_video_views': v_views,
                                'detected_niche': cand_niche,
                                'niche_name': NICHE_PROFILES.get(cand_niche, {}).get('name_vi') or 'Cùng Chủ Đề'
                            })
                            existing_names.add(uploader.lower())
                            if len(final_candidates) >= limit:
                                break
            except Exception as e:
                logger.warning(f"Lỗi fallback yt-dlp: {e}")

            # Cào avatar đa luồng cho các kênh còn thiếu avatar
            need_scrape = [c for c in final_candidates if not c.get('avatar_url') and c.get('channel_url')]
            if need_scrape:
                with ThreadPoolExecutor(max_workers=min(6, len(need_scrape))) as executor:
                    urls = [c['channel_url'] for c in need_scrape]
                    scraped_avatars = list(executor.map(self._scrape_channel_avatar, urls))
                    for c, av in zip(need_scrape, scraped_avatars):
                        if av:
                            c['avatar_url'] = av
                            c['avatar'] = av
                            c['thumbnail'] = av

        return final_candidates[:limit]
