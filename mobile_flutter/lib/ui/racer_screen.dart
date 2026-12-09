import 'dart:async';
import 'package:flutter/material.dart';
import 'package:sensors_plus/sensors_plus.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong2.dart';
import '../services/telemetry_service.dart';

class RacerScreen extends StatefulWidget {
  final TelemetryService service;
  const RacerScreen({super.key, required this.service});
  @override
  State<RacerScreen> createState() => _RacerScreenState();
}

class _RacerScreenState extends State<RacerScreen> {
  bool _bb = false, _showMap = false;
  double _sc = 1.0;
  Timer? _t;
  final _v = {'t1': true, 'line': true, 'speed': true, 'cog': true, 'polar': true, 'mark1': true, 'vmg': true, 'heel': true, 'rudder': true, 'tacks': true};

  @override
  void initState() {
    super.initState();
    _t = Timer.periodic(const Duration(milliseconds: 500), (_) { if (mounted) setState(() {}); });
  }

  @override
  void dispose() { _t?.cancel(); super.dispose(); }

  String _ft() {
    final n = DateTime.now().millisecondsSinceEpoch / 1000.0, g = widget.service.startTimestamp;
    if (g <= 0) return '05:00';
    final d = (g - n).round(), a = d.abs();
    return '${d > 0 ? '-' : '+'}${(a ~/ 60).toString().padLeft(2, '0')}:${(a % 60).toString().padLeft(2, '0')}';
  }

  void _cfg() {
    showModalBottomSheet(context: context, backgroundColor: const Color(0xFF111827), builder: (x) => StatefulBuilder(builder: (c, st) => Padding(padding: const EdgEInsets.all(14), child: Column(mainAxisSize: MainAxisSize.min, children: [
      DropdownButton<String>(value: widget.service.boatClass, dropdownColor: const Color(0xFF1E293B), items: TelemetryService.classSpecs.keys.map((e) => DropdownMenuItem(value: e, child: Text(e))).toList(), onChanged: (v) => { if (v != null) { widget.service.setBoatClass(v); st(() {}); } }),
      Row(children: [const Text('\u041c\u0430\u0441\u0448\u0442\u0430\u0431: '), Expanded(child: Slider(min: 0.75, max: 1.4, value: _sc, onChanged: (v) => { setState(() => _sc = v); st(() {}); }))]),
      Wrap(spacing: 6, children: _v.keys.map((k) => FilterChip(label: Text(k), selected: _v[k]!, onSelected: (v) => { setState(() => _v[k] = v); st(() {}); })).toList())
    ])));
  }

@override Widget build(BuildContext context){final s=widget.service;if(_bb)return Scaffold(backgroundColor:Colors.black,body:Center(child:OutlinedButton(onLongPress:()=>setState(()=>_bb=false),onPressed:(){},child:Text("\u0427\u0435\u0440\u043d\u044b\u0439 \u044f\u0449\u0438\u043a"))));final tl=<Widget>[];void add(String k,String l,String val,[Color ac=const Color(0xff38bdf8)]){if(_v[k]==true)tl.add(Container(decoration:BoxDecoration(color:const Color(0xff111827),border:Border(left:BorderSide(color:ac,width:5)),BorderRadius:BorderRadius.circular(10)),child:Column(MainAxisAlignment:MainAxisAlignment.center,children:[Text(l,style:TextStyle(fontSize:11*_sc,color:Colors.white60)),Text(val,TextAlign:TextAlign.center,style:TextStyle(fontSize:21*_sc,FontWeight:FontWeight.bold,color:Colors.white))])));} final pc=s.polarAdvice.contains("\u041e\u041f\u0422")?const Color(0xff22c55e):const Color(0xfff59e0b);add("t1","\u0422\u0410\u0419\u041c\u0415\u0420",_ft(),const Color(0xffef4444));add("line","\u0414\u041e \u041b\u0418\u041d\u0418\u0418",s.distToStartLineM.toStringasfixed(1)+" \u043c ("+s.distLineHulls.toStringasfixed(1)+" \u043a)");add("speed","\u0421\u041a\u041e\u0420\u041e\u0421\u0422\u042c",s.sogKmh.toStringasfixed(1)+" \u043a\u043c/\u0447",const Color(0xff22c55e));
add("cog","\u041a\u0423\u0420\u0421",s.cogDeg.round().toString()+" / "+s.compassDeg.round().toString());add("polar","\u041f\u041e\u041b\u042f\u0420\u0410",s.polarAdvice,pc);add("mark1","\u0414\u041e \u0417\u041d\u0410\u041a\u0410 1",s.distToMark1M.round().toString()+" \u043c ("+s.distMarkHulls.toStringasfixed(1)+" \u043a)");add("vmg","vmg",(s.sogKmh*0.72).toStringasfixed(1)+" \u043a\u043c/\u0447");add("heel","\u041a\u0420\u0415\u041d",s.heelDeg.round().toString());add("rudder","\u0420\u0423\u041b\u042c",s.rudderDeg.round().toString());add("tacks","\u041e\u0412/\u0424\u041e\u0420\u0414",s.tackCount.toString()+"/"+s.gybeCount.toString());final mks=<Marker>[Marker(point:LatLng(s.lat,s.lon),width:32,height:32,child:const Icon(Icons.navigation,color:Colors.cyanAccent,size:28))];s.marks.forEach((k,m)=>mks.add(Marker(point:LatLng((m["lat"] as num).toDouble(),(m["lon"] as num).toDouble()),width:40,height:40,child:const Icon(Icons.location_on,color:Colors.amber,size:24))));return Scaffold(backgroundColor:const Color(0xff090d16),appBar:AppBar(backgroundColor:const Color(0xff111827),title:Text(s.sailNumber+" · "+s.sogKmh.toStringasfixed(1)+" \u043a\u043c/\u0447"),actions:[IconButton(icon:Icon(_showmap?Icons.grid_view:Icons.map),onpressed:()=>setState(()=>_showmap=!_showmap)),IconButton(icon:const Icon(Icons.tune),onpressed:_cfg),IconButton(icon:const Icon(Icons.balance),onpressed:s.calibrateZero),IconButton(icon:const Icon(Icons.visibility_off),onpressed:()=>setState(()=>_bb=true))]),body:_showmap?FlutterMap(options:MapOptions(initialCenter:LatLng(s.lat,s.lon),initialZoom:15.5),children:[TileLayer(urlTemplate:"https://tile.openstreetmap.org/{z}/{x}/{y}.png",userAgentPackageName:"ru.parus.app"),Markerlayer(Markers:mks)]):GridView.count(padding:const EdgeInsets.all(8),crossAxisCount:2,childAspectRatio:1.45,mainAxisSpacing:8,crossAxisSpacing:8,children:tl));}}
