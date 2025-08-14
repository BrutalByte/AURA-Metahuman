"""
Enhanced Alerting System with ML-based Anomaly Detection
Provides intelligent alerting capabilities for the AURA dependency management system
"""

import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import smtplib
import requests
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart

from .metrics import get_metrics_manager, MetricsManager
from .correlation import get_correlation_id, get_request_context

logger = logging.getLogger(__name__)

class AlertSeverity(Enum):
    """Alert severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class AlertStatus(Enum):
    """Alert status"""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    SUPPRESSED = "suppressed"

@dataclass
class Alert:
    """Alert data structure"""
    id: str
    title: str
    description: str
    severity: AlertSeverity
    status: AlertStatus
    source: str
    metric_name: str
    current_value: float
    threshold_value: float
    timestamp: datetime
    correlation_id: Optional[str] = None
    labels: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

@dataclass
class AlertRule:
    """Alert rule configuration"""
    id: str
    name: str
    description: str
    metric_name: str
    condition: str  # "greater_than", "less_than", "equals", "anomaly"
    threshold: Optional[float] = None
    severity: AlertSeverity = AlertSeverity.MEDIUM
    enabled: bool = True
    labels: Dict[str, str] = field(default_factory=dict)
    notification_channels: List[str] = field(default_factory=list)
    cooldown_minutes: int = 15
    evaluation_window_minutes: int = 5
    min_data_points: int = 3

class AnomalyDetector:
    """ML-based anomaly detection for metrics"""
    
    def __init__(self, contamination: float = 0.1):
        self.contamination = contamination
        self.models: Dict[str, IsolationForest] = {}
        self.scalers: Dict[str, StandardScaler] = {}
        self.training_data: Dict[str, List[float]] = {}
        self.min_training_samples = 100
    
    def add_data_point(self, metric_name: str, value: float) -> None:
        """Add a data point for training"""
        if metric_name not in self.training_data:
            self.training_data[metric_name] = []
        
        self.training_data[metric_name].append(value)
        
        # Keep only recent data points
        if len(self.training_data[metric_name]) > 1000:
            self.training_data[metric_name] = self.training_data[metric_name][-1000:]
    
    def train_model(self, metric_name: str) -> bool:
        """Train anomaly detection model for a metric"""
        if metric_name not in self.training_data:
            return False
        
        data = self.training_data[metric_name]
        if len(data) < self.min_training_samples:
            return False
        
        try:
            # Prepare data
            X = np.array(data).reshape(-1, 1)
            
            # Scale data
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            # Train model
            model = IsolationForest(
                contamination=self.contamination,
                random_state=42,
                n_estimators=100
            )
            model.fit(X_scaled)
            
            # Store model and scaler
            self.models[metric_name] = model
            self.scalers[metric_name] = scaler
            
            logger.info(f"Trained anomaly detection model for {metric_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to train model for {metric_name}: {e}")
            return False
    
    def is_anomaly(self, metric_name: str, value: float) -> tuple[bool, float]:
        """Check if a value is anomalous"""
        if metric_name not in self.models:
            return False, 0.0
        
        try:
            model = self.models[metric_name]
            scaler = self.scalers[metric_name]
            
            # Scale the value
            X = np.array([[value]])
            X_scaled = scaler.transform(X)
            
            # Predict
            prediction = model.predict(X_scaled)[0]
            score = model.decision_function(X_scaled)[0]
            
            # -1 indicates anomaly, 1 indicates normal
            is_anomaly = prediction == -1
            
            # Convert score to confidence (0-1)
            confidence = max(0, min(1, (0.5 - score) * 2))
            
            return is_anomaly, confidence
            
        except Exception as e:
            logger.error(f"Error detecting anomaly for {metric_name}: {e}")
            return False, 0.0c
lass NotificationChannel:
    """Base class for notification channels"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
    
    async def send_notification(self, alert: Alert) -> bool:
        """Send notification for an alert"""
        raise NotImplementedError

class EmailNotificationChannel(NotificationChannel):
    """Email notification channel"""
    
    async def send_notification(self, alert: Alert) -> bool:
        """Send email notification"""
        try:
            smtp_server = self.config.get('smtp_server')
            smtp_port = self.config.get('smtp_port', 587)
            username = self.config.get('username')
            password = self.config.get('password')
            from_email = self.config.get('from_email')
            to_emails = self.config.get('to_emails', [])
            
            if not all([smtp_server, username, password, from_email, to_emails]):
                logger.error("Email configuration incomplete")
                return False
            
            # Create message
            msg = MimeMultipart()
            msg['From'] = from_email
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = f"[{alert.severity.value.upper()}] {alert.title}"
            
            # Create email body
            body = f"""
Alert: {alert.title}
Severity: {alert.severity.value.upper()}
Description: {alert.description}
Metric: {alert.metric_name}
Current Value: {alert.current_value}
Threshold: {alert.threshold_value}
Time: {alert.timestamp}
Source: {alert.source}

Correlation ID: {alert.correlation_id or 'N/A'}

Labels:
{json.dumps(alert.labels, indent=2)}

Metadata:
{json.dumps(alert.metadata, indent=2)}
            """
            
            msg.attach(MimeText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(username, password)
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email notification sent for alert {alert.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return False

class SlackNotificationChannel(NotificationChannel):
    """Slack notification channel"""
    
    async def send_notification(self, alert: Alert) -> bool:
        ")redfigut rules conndard alero("Sta logger.inf 
   ))
   ]
    ck"    ["slaEDIUM,
    verity.MrtSe      Aletotal",
  ions_atcy_operdenpen       "de
 Anomaly",ions ratndency Opepe"De
        aly",ions_anom_operatndency"depe      (
  ert_rulenomaly_al(create_a_alert_ruleddnager.a    alert_maions
ncy operator dependen fdetectio# Anomaly  
    )
   il"]
    )   ["emaIUM,
     erity.MEDev      AlertS
  accuracy7,  # 70%     0.an",
    _th      "less  curacy",
iction_ac"pred
        acy Low",iction Accur "Pred      ",
 owaccuracy_ln_tiopredic "
       e(rt_ruleshold_alecreate_thralert_rule(.add_gerert_mana    alcy drop
raccuction aedi   # Pr    
 )
]
    ), "slack"["email"      y.HIGH,
  ertSeverit      Al
  alth score80% he.8,  #      0  than",
    "less_     _score",
lthystem_hea "s,
       graded"Deth al "System He   ,
    h_degraded"ystem_healt  "s    rt_rule(
  ld_aleshorele(create_thalert_rumanager.add_ alert_   gradation
h deealt System h    
    #]
    ))
lack"["s     ,
   erity.MEDIUMSevert Al
       # 2 seconds   2.0,     n",
  eater_tha "gr",
       ation_request_dur"api       me",
 sponse Ti"High Re      ,
  me"ponse_tiigh_res     "ht_rule(
   alerhold__threscreatet_rule(.add_alerrt_managerle   a
 lertime ae tonsigh resp
    # H    ]
    ))
", "slack"  ["email   ,
   ity.HIGHver   AlertSe    r rate
 % erro5,  # 5 0.0    n",
   thareater_       "gtal",
 uests_to_req     "apite",
   h Error RaHig "      r_rate",
 ro"high_er        ert_rule(
ld_alshohrecreate_t_alert_rule(manager.add alert_
   alert error rate 
    # High
    ement"""y manag dependencs foralert ruled  standar"Set up  ""
  ) -> None:agerAlertManrt_manager: rules(alendard_alert_staef setup_ement

dncy managdepende for  rulesard alertnd

# Sta]
    )hannels or [on_ctificatinels=noon_chanficati      notiy,
  ritty=seve   severily",
     tion="anoma       condi
 ric_name,ric_name=met    met   r",
 s behavioouows anomalname} shn {metric_whe"Alert tion=f     descrip=name,
     name    ,
  id id=rule_
       AlertRule(return     ""
alert rule"n tectionomaly dereate an a  """C:
  lertRule-> A None
) t[str] =nels: Liscation_chan  notifiDIUM,
  rity.MEeve AlertSty =ertSeveriity: Alsever
    r,st_name:  metric   r,
   name: str,
 _id: stule   re(
 lert_rulaly_anomef create_a
    )

dnnels or []n_chaotificatiols=nion_channeficat        notiity,
verity=sever    se  
  ,sholdld=thresho        thre
ndition,on=coiti cond
       me,naetric_me=m metric_na      ",
 {threshold}} ioncondit_name} is {hen {metricn=f"Alert wscriptio
        deme=name,  na     
 rule_id,        id=
tRule( Aler
    return"""eulrt r-based ale thresholdate a"""Cre
    AlertRule: None
) -> ] =t[strisls: L_channecation
    notifiEDIUM,verity.M AlertSertSeverity =erity: Ale  sevat,
   floeshold: thrstr,
    condition: tr,
   c_name: s    metristr,
   name: tr,
 rule_id: se(
    ult_rld_alerate_threshos

def crelerut alermmon  coings for creatfunctiononvenience 

# Cernaglert_ma  return _aer()
  Manag= Alertr alert_manage      _
  ne:nager is Nort_maf _ale   inager
 l _alert_ma   globa"
 nce""ger insta manaalertlobal "Get the g"   "Manager:
 r() -> Alertanagelert_m get_a
def None
 =ertManager]onal[Al: Optieranagce
_alert_m instanrt manager alelobal

# G)leep(60yncio.s asait  aw     
         {e}") loop: uationevalr in alert rof"Erer.error(     logg      s e:
     tion a Excep    except    
    reak          b:
      celledErroro.Canasynciept      exc     
  inuteevery mte 0)  # Evalualeep(6syncio.st awai a              e_rules()
 f.evaluatwait sel  a            
   try:           unning:
self._r      while "
  t rules""uating alerop for evalnd lo""Backgrou"       > None:
 p(self) -on_loovaluati _esync def 
    a)
   opped"t manager sternfo("Algger.i       lo 
        ass
        p     r:
   celledErrosyncio.Canpt a    exce     sk
   on_tavaluati self._eawait                    try:
()
        _task.cancelaluationelf._ev         sk:
   uation_taslf._eval  if se      
 se
       nning = Fal  self._ru""
      t manager"the aler"""Stop     e:
    ) -> Nonlfdef stop(seasync   
    arted")
  t manager stfo("Alergger.in
        loion_loop())uatk(self._evaltaso.create_asynciask = ation_tlf._evalu
        se = Truenglf._runni     se       
   return
           :
  lf._running seif      ""
  manager"rt t the ale """Star     None:
   lf) ->(sert def sta
    asyncmit:]
    ory[-lif.alert_histeturn sel       r
 ory"""t alert hist   """Ge:
     st[Alert] 100) -> Lit =inimit: (self, lhistoryf get_alert_  de   
  alues())
 ts.vtive_alerelf.ac list(s   return"""
      alertsctiveet all a  """Grt]:
      [Ale List) ->(selfve_alertscti get_a   defe
    
 urn Fals      ret     
     ue
Trturn       re     utes")
 s} mintion_minutefor {duraed  suppresst_id}"Alert {aler.info(f   logger          
    )
       tion_minutesutes=duraimedelta(min + time.now()d] = datetacker[rule_icooldown_tr       self.[0]
     d.split('_')alert_i_id =        rule
     cooldown      # Set    
            RESSED
   tatus.SUPP= AlertSert.status  al        rt_id]
   lets[ative_aler = self.ac      alert      :
e_alertself.activ in sif alert_id"
        duration""ified  spec alert for appress an""Su
        " -> bool:60)tes: int = inu_mration: str, duert_idert(self, alal suppress_   def
 False
     return         
rue
       turn T     re    
   }"){user_idwledged by kno} act_id {alerlertf"Ao(nf    logger.i              
     )
 tetime.now( = danowledged_att.ack     alerd
       ser_i= udged_by t.acknowle aler
           EDGEDWLStatus.ACKNOs = Alerttatulert.s          a
  alert_id]lerts[ive_a = self.act       alertts:
     ve_alerself.actilert_id in   if a""
      "e an alert"Acknowledg""         -> bool:
id: str): str, user_alert_idelf, rt(s_aleedgewlkno  def ac
    
  ame}: {e}")a {channel_nification ving notndirror se.error(f"Egger        lo  
          n as e:pt Exceptio       exce    )
     }"{alert.id} for alert meannel_nachcation via {d notifio senailed tror(f"Fgger.er         lo                else:
           )
        }".idrtt {alefor aler_name} ia {channelnt vification seo(f"Notinfogger.   l                      success:
if                 ert)
   ification(alnd_notnel.seit chans = awa      succes       ]
       channel_name_channels[cationtifi = self.no channel                try:
           
        channels:tion_icatiff.noin selname hannel_ if c          nels:
 me in chanel_nafor chann        ls"""
annepecified chons to snotificati""Send       "  :
nestr]) -> No List[ channels:rt: Alert,alelf, cations(send_notifiync def _se 
    as(10)]
   gefor _ in ran, 100) niform(0[random.u     return 
   andom    import r    mmy data
urn duretow, For n       # s storage
 tric actual metegrate withhis would in # T""
       tion)"entalder implem(placehotric data cent me"""Get re
        loat]:[ft) -> Listminutes: inw_ str, windotric_name:ta(self, meic_dat_metr _geasync def
    ")
    alert.title}lved: {"Alert resoo(fger.inf         log   
           
 alert_id]rts[tive_alef.ac sel    del          
         
 ent_timet = currved_at.resol    aler     SOLVED
   Status.RErttatus = Alelert.s a       
    d]t_is[aleractive_alertlf. alert = se       alert
    e lv # Reso         alerts:
  lf.active_ se_id inrt and alertalenot should_   elif      
     
       ")t.title}ed: {alerlert triggerg(f"Aarninger.w      log          
 )
       nnelscation_chae.notifit, rullerfications(a_send_notif. selwait          aations
  Send notific          #       
  
      urrent_time.id] = cracker[ruleown_t.cooldelf  s        ert)
  alnd(.appeoryrt_histale  self.          alert
ert_id] = ve_alerts[al self.acti       
               )
             copy()
e.labels.ul   labels=r     
        on_id(),correlati=get_ation_id  correl         ime,
     =current_t   timestamp          .0,
   reshold or 0e.thld_value=rulthresho                e,
lu=current_varent_value        cur
        ric_name,ame=rule.metmetric_n                ",
nagerert_maource="al    s            s.ACTIVE,
Statuus=Alert  stat       ty,
       erie.sev=rul    severity       
     on,tirule.descripon=ptiescri   d         
    ule.name,=rtle     ti        id,
     id=alert_             t(
 t = Aler       aler
     w alertneCreate          # :
   ertstive_alself.ac_id not in rtalert and  should_ale       if
        
 ame}"le.metric_nd}_{ruf"{rule.it_id = ler        ave alert
olreate or res # C   
            return
           60:
      tes *_minuule.cooldownnds() < rotal_secoast_alert).t_time - l (currentert andast_alf l      i     (rule.id)
 er.getown_track= self.cooldlast_alert            rt:
 aleshould_       if ldown
 heck coo # C   
         0.7
   nce >  confidemaly andanoalert = is_uld_         shoe)
   alunt_vme, curretric_nale.me_anomaly(ruector.isdet.anomaly_ selfdence =y, confiomalan   is_
                me)
     ric_nametle.rudel(ain_mor.trdetectolf.anomaly_         se):
       _namee.metricdels.get(rultector.monomaly_def not self.a     i          
  ue)
       ame, valtric_nrule.met(a_poinadd_datctor.temaly_de  self.ano              c_data:
e in metrior valu    fed
        f needrain model i    # T
        maly":"ano== n ule.conditio   elif r
      < 0.001.threshold)ue - ruleurrent_val abs(c =alert    should_     
   s not None:d ile.thresholnd ru a"quals== "etion le.condilif ru
        ee.thresholdue < rulnt_val = currelertuld_a sho           t None:
d is noreshol.thlehan" and ru"less_t on ==rule.conditi   elif d
     ol.threshle> runt_value re_alert = curshould            None:
not eshold is e.thrand rulhan" "greater_tition == rule.cond  if  
         .0
    _data else 0metric] if a[-1tric_datalue = ment_vrre
        cualse = Falertould_
        shck condition    # Che 
           rn
etu         rts:
   poinin_data_< rule.mic_data) etr len(m   if          
 tes)
  ow_minuindaluation_w.ev rulemetric_name,ule.ta(rt_metric_da_geawait self.tric_data =  me     e)
  trics storagl mee with actuaintegrats would thidata (c trirecent me Get        #
 t rule"""ersingle al"Evaluate a " "ne:
       > Noatetime) -time: dcurrent_Rule, Alertle: ule(self, ru_raluateync def _ev 
    as  {e}")
 {rule.id}: ng rule  evaluatiroror(f"Erlogger.err         
       tion as e:xcep    except E  
      urrent_timerule.id] = cation[valulast_elf. se            ime)
   rent_tcurule, (rte_rule._evalualfse  await             :
  ry t            
          nue
 nti    co       
      minimum minute0:  # 1conds() < 6al).total_se last_event_time -curr and (_eval   if last
         get(rule.id)ion.uatf.last_evalal = selast_ev   l
         tionevaluace last d sinpassetime has h ugheck if eno        # C      
         
 nue      conti
          led:rule.enab   if not        
  lues():rt_rules.va self.alee in     for rul       
   now()
 atetime.e = dcurrent_tim"
        ""esll alert rul"Evaluate a ""       None:
> es(self) -evaluate_rul async def   
   ")
  me}nnel.nahahannel: {cication cd notif"Addefogger.info(     l   nnel
ame] = chachannel.nnels[hantion_cf.notifica        sel"
"nnel"hation c notifica"""Add a
        e: Non->l) onChanneotificatinnel: Nha channel(self,ication_cotif add_n
    def
    d}"): {rule_irt ruleoved ale.info(f"Rem  logger   
       id]s[rule_f.alert_rule     del sel   ules:
    _relf.alert in s  if rule_id""
      t rule"e an alermovRe    """None:
     -> d: str) rule_it_rule(self,emove_alerf r   de
    
 ").name}: {rulerulert "Added alenfo(f.i logger     
  id] = rulee.[rullert_rules self.a   "
    e"" alert rul"""Add an        ) -> None:
tRule: Aler, rulele(selfrt_ru_aledef add      
 ] = None
 syncio.Tasktional[aask: Opation_tf._evalu   sel  
   Falseg = nin  self._run
      asksnd toukgr # Start bac      
     
    ime] = {}t[str, datet: Dic_trackeroldown self.co      {}
  time] =ct[str, date: Divaluation_e.last    self    = []
[Alert] : Listlert_history    self.a = {}
    onChannel]icatiNotifr, Dict[stnels: tion_chantifica   self.no = {}
     str, Alert] Dict[s:rtf.active_ale     sel = {}
   , AlertRule]trt[srules: Diclf.alert_
        se()malyDetectornoector = Adetly_f.anoma     selnager()
   _metrics_maager or getetrics_manr = m_manageetrics      self.m= None):
  ] agerManl[Metrics Optionaics_manager:(self, metrdef __init__   
    
 ons"""notificati and ertsals """Manager:
    rtManages Alese

clas return Fal           ")
ication: {e}hook notifto send web"Failed ror(f  logger.er           e:
 asExceptionexcept        
   
          e  return Tru   ")
        {alert.id}lertnt for ation sek notificaf"Webhooogger.info( l    
                   s()
_staturaise_fornse.spo re        ut)
   ut=timeotimeors=headers, ad, headelo json=payrl,ests.post(uqu re  response =      hook
    d web # Sen                     
   }
       
    atalert.metad": adata     "meta   
        ert.labels, albels":"la             id,
   ation_lert.correl_id": arrelation  "co           rmat(),
   fop.iso.timestammp": alert "timesta           ue,
    althreshold_v": alert.luevashold_re   "th           ,
  t_value.currenert_value": alcurrent    "            ic_name,
rt.metrname": ale  "metric_              
ource,": alert.s "source          
     alue,ert.status.vtatus": al   "s            ue,
 y.valveritlert.sey": a   "severit           n,
  scriptio.de: alertiption"     "descr           tle,
 alert.tile":     "tit    d,
       t.i"id": aler           
      {yload =         papayload
    # Create         
            
   urn False      ret
          d")t configurehook URL no"Webor( logger.err            ot url:
       if n           
      
   0)', 1timeoutget('ig.self.confmeout =        ti    s', {})
 'headerfig.get(lf.coners = seadhe          t('url')
  ig.geconf = self.         url
   ry:     t""
   tion"tificawebhook noend """S        ) -> bool:
rt: Alertn(self, aleicatio send_notifc defyn
    as"""
    nelion chan notificat webhookericen """G   :
l)nneicationChanel(NotifationChanokNotific Webholass

cn False      retur")
      tion: {e}ificaotlack n to send Sf"Failedor(  logger.err         
 eption as e: Excpt       exce 
        True
        return         .id}")
alert {alertor ion sent fk notificatacf"Slgger.info(     lo       
        )
    us(atse_for_stse.rai   respon
          timeout=10)=payload,_url, json(webhookost.pequestsresponse = r            to Slack
d   # Sen    
                         }
}]
             ))
        amp(amp.timest.timestert": int(al"ts                 '}",
   n_id or 'N/Aorrelatio.c {alertion ID:relat"Corfooter": f         "            ],
          }
         ueort": Tr "shformat(),amp.isoimestrt.t ale"value":e", "Tim:   {"title"                   True},
   hort": urce, "s alert.soe":", "valu"Sourcee": titl"          {             
 ": True},short_value), "oldrt.thresh str(aleue":"valreshold", tle": "Th     {"ti          
         True},t": lue), "shorurrent_va.ctr(alert: s, "value"lue"Vant urre": "C"title   {                  e},
   short": Tru, "nameric_lert.metue": a", "val"Metric": tle{"ti                  
      ": True},rt), "sholue.upper(erity.vaeve": alert.s "valueverity",: "S  {"title"              [
        "fields":                  tion,
   criprt.destext": ale  "                t.title,
  ere": al     "titl            r,
   olo cr":colo      "         ": [{
     hments "attac               ing:",
 ":warnn_emoji":  "ico              ts",
er: "AURA Alsername" "u            ,
   el channnel":    "chan          d = {
  payloa             
        
   8080")"#80, everityget(alert.s      }."
       "#8b0000ICAL:ty.CRITeveri     AlertS           ",
H: "#ff0000rity.HIG   AlertSeve           
  f9500","#fEDIUM: y.Mrit   AlertSeve           ,
  a64f" "#36W:LOverity.   AlertSe           r = {
         cologe
      Slack messa    # Create
              
       False return         
      figured")ot conok URL n webhoor("Slackr.err   logge           
  ebhook_url:t wf no i            
   
        #alerts')annel', 'ig.get('ch= self.confel       chann     
 url')('webhook_f.config.get= selwebhook_url        :
        try    ""
 ification"d Slack not"""Sen