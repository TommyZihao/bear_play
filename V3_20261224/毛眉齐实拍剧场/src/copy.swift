import AppKit
import Foundation
let url = URL(fileURLWithPath: CommandLine.arguments[1])
let data = try Data(contentsOf: url)
let isPNG = data.starts(with:[137,80,78,71,13,10,26,10])
guard isPNG || data.starts(with:[71,73,70,56]) else { exit(2) }
let board = CommandLine.arguments.contains("--test") ? NSPasteboard.withUniqueName() : NSPasteboard.general
let item = NSPasteboardItem()
item.setString(url.absoluteString, forType: .fileURL)
let format = isPNG ? NSPasteboard.PasteboardType.png : NSPasteboard.PasteboardType("com.compuserve.gif")
item.setData(data, forType: format)
board.clearContents()
guard board.writeObjects([item]), board.string(forType:.fileURL)==url.absoluteString, board.data(forType:format)==data else { exit(3) }
if CommandLine.arguments.contains("--test") { board.releaseGlobally() }
