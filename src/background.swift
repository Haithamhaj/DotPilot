import AppKit
import ApplicationServices
let ws=NSWorkspace.shared
func emit(_ data:[String:Any])->Never {
 print(String(data:try! JSONSerialization.data(withJSONObject:data),encoding:.utf8)!)
 exit(data["error"] == nil ? 0:1)
}
func stop(_ why:String)->Never {emit(["error":why])}
func attr(_ node:AXUIElement,_ key:String)->AnyObject? {
 var v:CFTypeRef?
 guard AXUIElementCopyAttributeValue(node,key as CFString,&v) == .success else{return nil}
 return v
}
func str(_ n:AXUIElement,_ k:String)->String {attr(n,k) as? String ?? ""}
func front()->pid_t {ws.frontmostApplication?.processIdentifier ?? -1}
func point()->CGPoint {CGEvent(source:nil)?.location ?? .zero}
guard AXIsProcessTrusted() else{stop("Accessibility unavailable")}
let args=CommandLine.arguments
guard args.count==3 || (args.count==4 && args[3]=="clock-tab") else{stop("Expected app path and label")}
let expected=URL(fileURLWithPath:args[1]).resolvingSymlinksInPath()
let running=ws.runningApplications.filter{$0.bundleURL?.resolvingSymlinksInPath().path==expected.path}
guard running.count==1,let target=running.first else{stop("Expected one running app")}
let pid=target.processIdentifier
let original=front(),mouse=point()
guard original>0,ws.frontmostApplication?.bundleIdentifier != "com.apple.loginwindow" else{stop("Session unavailable")}
guard pid != original else{stop("Expected background application")}
let ax=AXUIElementCreateApplication(pid)
AXUIElementSetMessagingTimeout(ax,0.5)
guard let windows=attr(ax,"AXWindows") as? [AXUIElement], windows.count==1,let win=windows.first else{stop("Expected a single window")}
let started=Date()
func guardState(){
 if front() != original || target.isTerminated || CGEventSource.keyState(.combinedSessionState,key:53){stop("Stopped: focus or application changed")}
 if Date().timeIntervalSince(started)>5{stop("Inspection timed out")}
}
func nodes()->[AXUIElement]{
 guardState()
 guard let windows=attr(ax,"AXWindows") as? [AXUIElement],windows.count==1,CFEqual(windows[0],win) else{stop("Window changed")}
 var all=[win],i=0
 while i<all.count {
  if i%12==0{guardState()}
  let el=all[i];i+=1
  var owner:pid_t=0
  guard AXUIElementGetPid(el,&owner) == .success,owner==pid else{stop("Unexpected owner")}
  let role=str(el,"AXRole")
  if ["AXTextArea","AXTextField","AXWebArea"].contains(role) || str(el,"AXSubrole")=="AXSecureTextField"{continue}
  all += attr(el,"AXChildren") as? [AXUIElement] ?? []
  if all.count>600{stop("Inspection limit")}
 }
 guardState()
 return all
}
func lookup()->AXUIElement{
 let hits=nodes().filter{el in
  ["AXButton","AXRadioButton","AXTab","AXCheckBox"].contains(str(el,"AXRole")) &&
  ["AXTitle","AXDescription"].contains{str(el,$0)==args[2]}
 }
 guard hits.count==1 else{stop(hits.isEmpty ? "Label not found" : "Ambiguous label")}
 return hits[0]
}
let x=lookup()
usleep(120000)
guard CFEqual(x,lookup()) else{stop("Target changed")}
guardState()
let value=attr(x,"AXValue") as? NSNumber
var report:[String:Any]=["verified":true,"role":str(x,"AXRole"),"sameMouse":point()==mouse,"scope":"background_label_only"]
if str(x,"AXRole")=="AXRadioButton",let v=value {report["selected"]=v.boolValue}
if args.count==4 {
 guard expected.path=="/System/Applications/Clock.app",target.bundleIdentifier=="com.apple.clock",
       ["World Clock","Stopwatch"].contains(args[2]),str(x,"AXRole")=="AXRadioButton",let v=value else{stop("Unsupported background tab")}
 report["scope"]="clock_tab"
 report["performed"]=false
 if !v.boolValue {
  guardState()
  guard point()==mouse && !CGEventSource.buttonState(.combinedSessionState,button:.left) else{stop("Input changed")}
  let code=AXUIElementPerformAction(x,"AXPress" as CFString)
  guard code == .success else{stop("Tab not confirmed. Inspect before retry")}
  usleep(350000)
  guardState()
  let y=lookup()
  guard str(y,"AXRole")=="AXRadioButton",(attr(y,"AXValue") as? NSNumber)?.boolValue==true else{stop("Selection unconfirmed. Do not replay")}
  report["performed"]=true
  report["selected"]=true
 }
}
guardState()
report["sameMouse"]=point()==mouse
report["elapsed_ms"]=Int(Date().timeIntervalSince(started)*1000)
emit(report)
