"""Offline, policy-first draft generator. No messages are sent."""
import argparse, csv, re, unicodedata
from collections import Counter
from pathlib import Path
from datetime import datetime

RULES = {
 'refund_request': r'\brefund\b|cancel.*(?:order|purchase)|return my money|money back',
 'job_guarantee_question': r'\b(?:job|placement|internship)\b|companies.*call',
 'certificate_not_received': r'\bcertificate\b|name correction',
 'login_issue': r'\b(?:login|logout|otp|password)\b|log in|reset email',
 'course_access': r'course.*(?:khul|locked|access|not open)|access.*(?:nahi|not|missing)|module.*locked|videos?.*loading|audio.*missing|find my purchased course',
 'payment_failed': r'payment.*(?:fail|pending|declin)|transaction.*(?:fail|pending)|(?:money|amount|paisa).*?(?:debit|deduct|gone|kat)',
 'price_question': r'\b(?:price|discount|emi|cost|mehenga|fees)\b',
}
STOP = r'\b(?:unsubscribe(?: me)?|remove my number|opt out|stop messages|messages band karo|message bhejna band karo|stop sending (?:me )?messages|mat bhejo message|message mat bhejo|do not send.*messages|don t send.*messages)\b'
HINDI = r'\b(?:bhai|kya|hai|nahi|nahin|kiya|paisa|gaya|khula|khul|raha|milega|milegi|bhejo|baar|chahiye|galti|pehle|liye|baad|dilwaoge|mehenga|kyun|wale|aaya|ka|kab)\b'
FIELDS = ['intent','candidate_intents','language','resolution_status','needs_review','review_reason','drafted_reply','policy_compliant','duplicate_text']

def normalize(s):
    s=unicodedata.normalize('NFKC',s).casefold()
    s=re.sub(r'(?<!\d)\.|\.(?!\d)',' ',s)
    return ' '.join(re.sub(r'[^\w%.]+',' ',s).split())

def classify(s):
    bare = re.sub(r'\b(?:hello|hi|sir|bhai|urgent|please|help|pls|reply|asap|thanks)\b',' ',s).strip()
    if (re.search(STOP,s) or bare == 'stop') and not re.search(r'\b(?:don t|do not|never) (?:unsubscribe|stop)\b',s):
        return 'stop_messages',['stop_messages'],False
    hits=[k for k,p in RULES.items() if re.search(p,s)]
    # Certificate is incidental when the actual question concerns employment.
    if 'job_guarantee_question' in hits and re.search(r'after certificate|certificate ke baad',s):
        if 'certificate_not_received' in hits: hits.remove('certificate_not_received')
    if 'course_access' in hits and 'payment_failed' in hits:
        return 'course_access',hits,True
    return (hits[0] if len(hits)==1 else ''),hits,len(hits)!=1

def draft(message):
    s=normalize(message or '')
    h=bool(re.search(HINDI,s)); lang='Hinglish' if h else 'English'
    intent,hits,amb=classify(s)
    status='ready'; reason=''
    def say(en,hi): return hi if h else en
    def ask(why,en,hi,manual=False):
        nonlocal status,reason
        status='manual_review' if manual else 'clarification_required'; reason=why
        return say(en,hi)
    if intent=='stop_messages':
        reply=say('You have been unsubscribed from our messages.','Aapko messages se unsubscribe kar diya gaya hai.')
    elif not intent:
        reply=ask('Missing or conflicting intent','Could you please clarify what you need help with?','Please batayein aapko kis cheez mein help chahiye?',True)
    elif intent=='payment_failed':
        if re.search(r'\b(?:failed|declined|fail)\b',s) and re.search(r'\b(?:debited|deducted|gone|kat|kata)\b',s) and not re.search(r'pending|not (?:failed|debited|deducted)|no money|never (?:failed|debited|deducted)|(?:wasn t|isn t) (?:failed|debited|deducted)|(?:debited|deducted|kata|kat) nahi',s):
            reply=say('For failed payments with money debited, auto-reversal takes 5-7 working days. Please share the UPI transaction ID.','Failed payment mein paisa katne par auto-reversal 5-7 working days mein hota hai. Please UPI transaction ID share karein.')
        else: reply=ask('Failure or debit not confirmed','Please confirm the current payment status and whether money was debited. If you paid via UPI, please share the transaction ID.','Please current payment status aur paisa kata hai ya nahi confirm karein. UPI se pay kiya hai toh transaction ID share karein.')
    elif intent=='refund_request':
        # Explicit elapsed days and watched percentage only; never infer from price.
        days=re.search(r'\b(\d+)\s*(?:days? ago|din pehle)\b',s)
        d=int(days[1]) if days else (1 if 'yesterday' in s else None)
        pct=re.search(r'\b(?:watched|viewed|completed)\s*(\d+(?:\.\d+)?)\s*%|\b(\d+(?:\.\d+)?)\s*%\s*(?:watched|viewed|completed|dekha)',s)
        p=float(pct[1] or pct[2]) if pct else None
        if p is not None and (not 0<=p<=100 or re.search(r'not (?:watched|viewed|completed)|(?:haven t|have not|didn t) (?:watched|viewed|completed|watch|view|complete)',s)): p=None
        if (d is not None and d>7) or (p is not None and p>=30):
            reply=say('Under the refund policy, this purchase is not eligible for a refund. We can offer a course switch.','Refund policy ke hisaab se refund nahi mil sakta. Hum course switch offer kar sakte hain.')
        elif d is not None and p is not None:
            reply=say('Based on the details you shared, you meet the full refund conditions: within 7 days of purchase and under 30% watched.','Aapki di hui details ke hisaab se full refund ki conditions poori hain: purchase ke 7 din ke andar aur 30% se kam course dekha hai.')
        else:
            base=say('A full refund is available within 7 days of purchase if under 30% of the course is watched; otherwise, we offer a course switch.','Purchase ke 7 din ke andar full refund milta hai agar 30% se kam course dekha hai; warna course switch offer karte hain.')
            question=say('Please share '+('your purchase date and ' if d is None else '')+'the percentage watched.' if p is None else 'Please share your purchase date.','Please '+('purchase date aur ' if d is None else '')+'kitna percent course dekha hai batayein.' if p is None else 'Please purchase date batayein.')
            reply=ask('Refund eligibility incomplete',base+' '+question,base+' '+question)
    elif intent=='certificate_not_received':
        if re.search(r'name correction|correct (?:my )?name|name (?:is )?(?:wrong|incorrect)|naam galat',s): reply=say('Certificate name corrections take 48 hours.','Certificate par name correction mein 48 hours lagte hain.')
        elif re.search(r'test pass kiya|passed (?:the )?final test',s) and not re.search(r'not pass|didn t pass|test pass nahi|test nahi pass',s): reply=say('Certificates are issued within 24 hours of passing the final test.','Final test pass karne ke 24 hours ke andar certificate issue hota hai.')
        elif 'link not working' in s: reply=ask('No certificate link troubleshooting policy','Please share the course name and the error shown when opening the certificate link.','Please course ka naam aur certificate link kholne par jo error aa raha hai batayein.',True)
        else: reply=ask('Final test result or timing unknown','Certificates are issued within 24 hours of passing the final test. Please confirm whether and when you passed it.','Final test pass karne ke 24 hours ke andar certificate issue hota hai. Please batayein test pass kiya hai ya nahi aur kab.')
    elif intent=='job_guarantee_question': reply=say('The course offers skills, a certificate and practice. We cannot guarantee a job, placement or internship.','Course mein skills, certificate aur practice milti hai. Job, placement ya internship ki guarantee nahi hai.')
    elif intent=='price_question':
        if 'discount' in s and 'emi' in s: reply=say('No discount codes are available right now, and EMI is not available.','Abhi discount codes aur EMI available nahi hain.')
        elif 'discount' in s: reply=say('No discount codes are available right now.','Abhi koi discount code available nahi hai.')
        elif 'emi' in s: reply=say('EMI is not available.','EMI available nahi hai.')
        elif 'data analytics' in s and 'data analytics pro' not in s: reply=ask('Course variant unclear','Courses cost Rs 249; Data Analytics Pro costs Rs 1,499. Are you referring to Data Analytics Pro?','Courses ki price Rs 249 hai; Data Analytics Pro ki Rs 1,499 hai. Kya aap Data Analytics Pro ki baat kar rahe hain?')
        elif 'data analytics pro' in s: reply=say('Data Analytics Pro costs Rs 1,499.','Data Analytics Pro ki price Rs 1,499 hai.')
        else: reply=say('The price is Rs 249 per course.','Course ki price Rs 249 hai.')
    elif intent=='login_issue':
        if 'otp' in s: en,hi='Please confirm whether you are using the app or website and whether the OTP request shows an error.','Please batayein app ya website use kar rahe hain aur OTP request par koi error dikh raha hai ya nahi.'
        elif 'user not found' in s: en,hi='Sorry for the inconvenience. Please confirm whether you are using the app or website and the same login method used at registration.','Asuvidha ke liye maaf kijiye. Please batayein app ya website use kar rahe hain aur registration wala login method use kar rahe hain ya nahi.'
        elif 'reset email' in s: en,hi='Please confirm when you requested the password reset and whether the request showed an error.','Please batayein password reset kab request kiya aur koi error dikh raha tha ya nahi.'
        elif 'app' in s: en,hi='Please share your device type and whether an error appears before you are logged out.','Please device type batayein aur logout se pehle koi error dikh raha hai ya nahi.'
        else: en,hi='Please share any error shown during login and whether you are using the app or website.','Please login ka error batayein aur app ya website use kar rahe hain confirm karein.'
        reply=ask('No approved login resolution',en,hi,True)
    else:
        if amb or 'payment' in s or 'deducted' in s:
            en='Please share the course name and confirm whether payment shows successful, pending or failed.'; hi='Please course ka naam aur payment successful, pending ya failed dikh raha hai confirm karein.'
            if 'upi' in s: en+=' Please share the UPI transaction ID.'; hi+=' UPI transaction ID bhi share karein.'
            reply=ask('Access issue with unresolved payment context',en,hi)
        else:
            if 'audio' in s: en,hi='Please share the course name and confirm whether audio is missing only in that lesson or in other lessons too.','Please course ka naam batayein aur confirm karein audio sirf us lesson mein missing hai ya aur lessons mein bhi.'
            elif 'find my purchased course' in s: en,hi='Please share the purchased course name and whether you are using the app or website.','Please purchased course ka naam batayein aur app ya website use kar rahe hain confirm karein.'
            elif 'videos' in s: en,hi='Please share the course name and whether all videos or only specific lessons fail to load.','Please course ka naam batayein aur confirm karein sab videos load nahi ho rahe ya kuch lessons mein problem hai.'
            elif 'app' in s: en,hi='Please share the course name and any error shown when opening it in the app.','Please course ka naam aur app mein course kholte waqt jo error dikh raha hai batayein.'
            else: en,hi='Please share the course name and what happens when you try to access it.','Please course ka naam aur access karte waqt kya problem aa rahi hai batayein.'
            reply=ask('No approved access troubleshooting',en,hi,True)
    result=dict(intent=intent,candidate_intents='|'.join(hits),language=lang,resolution_status=status,needs_review=status!='ready',review_reason=reason,drafted_reply=reply)
    result['policy_compliant']=validate(result)
    if not result['policy_compliant']: raise ValueError('Draft validation failed: '+repr(result))
    return result

def validate(r):
    t=r['drafted_reply']; low=t.lower()
    return (0<len(t.split())<60 and not any(unicodedata.category(c)=='So' for c in t) and not re.search(r'instant refund|guaranteed job|guaranteed placement',low) and (r['intent']!='stop_messages' or ('\n' not in t and t in ('You have been unsubscribed from our messages.','Aapko messages se unsubscribe kar diya gaya hai.'))) and ('5-7 working days' not in t or (r['intent']=='payment_failed' and 'UPI transaction ID' in t)))

def process(source,dest):
    with open(source,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f); fields=reader.fieldnames or []; rows=list(reader)
    if not {'message_id','received_at','message'}<=set(fields) or set(fields)&set(FIELDS): raise ValueError('Invalid input schema')
    counts=Counter(r['message'] for r in rows); ids=Counter(r['message_id'] for r in rows)
    out=[]
    for row in rows:
        if None in row or any(v is None for v in row.values()): raise ValueError('Malformed CSV row')
        result=draft(row['message']); issues=[]
        if not row['message_id'].strip() or ids[row['message_id']]>1: issues.append('Missing or duplicate ID')
        try: datetime.fromisoformat(row['received_at'])
        except ValueError: issues.append('Invalid timestamp')
        if issues: result.update(needs_review=True,resolution_status='manual_review',review_reason='; '.join(filter(None,[result['review_reason'],*issues])))
        out.append(dict(row,**result,duplicate_text=counts[row['message']]>1))
    with open(dest,'w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields+FIELDS); writer.writeheader(); writer.writerows(out)
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('input'); parser.add_argument('output'); args=parser.parse_args()
    rows=process(args.input,args.output); print(len(rows),Counter(r['intent'] for r in rows),Counter(r['resolution_status'] for r in rows))
